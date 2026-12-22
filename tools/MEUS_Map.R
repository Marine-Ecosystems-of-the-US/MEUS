# MEUS 1.0.0 | Convert a regular lat/lon CSV grid into JSON
# Put your CSV in the R working directory. Install once:
# install.packages("jsonlite")

# -------------------- EDIT THIS SECTION --------------------

input_csv <- "example_sst_trend_grid.csv"
output_dir <- "."

indicator <- "sst_trend"
region <- "example:california_current"
source <- "Synthetic demonstration only (not observed data)"
period_start <- "2000-01-01"
period_end <- "2026-12-31"
primary_variable <- "trend"
variant <- "default"
longitude_convention <- "-180_to_180"  # or "0_to_360"

# Each name below must match a CSV column.
variables <- list(
  trend = list(units = "degC decade-1", description = "SST trend"),
  trend_se = list(units = "degC decade-1", description = "Standard error of SST trend")
)

# -------------------- EXPORT (NO EDITS NEEDED) --------------------

library(jsonlite)
data <- read.csv(input_csv, check.names = FALSE, na.strings = c("", "NA", "NaN"),
                 stringsAsFactors = FALSE)

stopifnot(nrow(data) > 0, !anyDuplicated(names(data)),
          all(c("latitude", "longitude", names(variables)) %in% names(data)),
          primary_variable %in% names(variables),
          !any(c("latitude", "longitude") %in% names(variables)),
          is.numeric(data$latitude), is.numeric(data$longitude),
          all(is.finite(data$latitude)), all(is.finite(data$longitude)))

# Infer ascending axes from cell centers, regardless of CSV row order.
latitude <- sort(unique(data$latitude))
longitude <- sort(unique(data$longitude))
regular <- function(x) {
  if (length(x) < 3L) return(TRUE)
  dx <- diff(x)
  all(abs(dx - dx[1]) <= pmax(1e-7, 1e-7 * pmax(abs(dx), abs(dx[1]))))
}
if (!regular(latitude) || !regular(longitude))
  stop("CSV coordinates must form regularly spaced latitude and longitude axes.")
stopifnot(all(latitude >= -90 & latitude <= 90),
          longitude_convention %in% c("-180_to_180", "0_to_360"))
if (longitude_convention == "-180_to_180") {
  stopifnot(all(longitude >= -180 & longitude < 180))
} else {
  stopifnot(all(longitude >= 0 & longitude < 360))
}
if (anyDuplicated(data[c("latitude", "longitude")]))
  stop("Only one row per latitude/longitude pair is allowed.")

# Put every variable on the same [latitude][longitude] grid.
# Missing cells stay NA (JSON null); no averaging or interpolation.
ij <- cbind(match(data$latitude, latitude), match(data$longitude, longitude))
values <- setNames(lapply(names(variables), function(name) {
  x <- data[[name]]
  if (is.numeric(x) && any(is.infinite(x)))
    stop(paste("Infinite values in", name, "- use NA for missing values."))
  grid <- matrix(NA, nrow = length(latitude), ncol = length(longitude))
  grid[ij] <- x
  # Unnamed lists retain JSON array shape even for a single cell or axis.
  lapply(seq_along(latitude), function(i) as.list(grid[i, ]))
}), names(variables))

# Same 10 required fields as MEUS_Records.R, with geographic data.
product <- list(
  schema_version = "1.0.0",
  indicator = indicator,
  product_type = "map",
  region = region,
  source = source,
  period = list(start = period_start, end = period_end),
  temporal_resolution = "period",
  primary_variable = primary_variable,
  variables = variables,
  data = list(latitude = as.list(latitude),
              longitude = as.list(longitude),
              longitude_convention = longitude_convention,
              values = values)
)
if (variant != "default") product$variant <- variant

filename <- paste0(paste(gsub(":", "__", region, fixed = TRUE),
                         indicator, variant, "map", period_start, period_end,
                         sep = "__"), ".json")
dir.create(output_dir, recursive = TRUE, showWarnings = FALSE)
path <- file.path(output_dir, filename)
write_json(product, path, auto_unbox = TRUE, na = "null", digits = NA, pretty = TRUE)
message("Saved: ", path, " (ready for central MEUS validation)")
