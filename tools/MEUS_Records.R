# MEUS 1.0.0 | Convert a CSV time series or summary into JSON
# Put your CSV in the R working directory. Install once:
# install.packages("jsonlite")

# -------------------- EDIT THIS SECTION --------------------

input_csv <- "example_monthly_ph.csv"
output_dir <- "."

indicator <- "ocean_acidification"
product_type <- "timeseries"  # or "summary"
region <- "example:california_current"
source <- "Synthetic demonstration only (not observed data)"
temporal_resolution <- "monthly"
primary_variable <- "ph"
variant <- "default"

# Each name below must match a CSV column. Numeric is the default type.
# For a text category, add data_type = "string" to its variable definition.
variables <- list(
  ph = list(units = "1", description = "Monthly mean pH (total scale)"),
  ph_ci_lower = list(units = "1", description = "Lower illustrative 95% confidence limit of ph"),
  ph_ci_upper = list(units = "1", description = "Upper illustrative 95% confidence limit of ph")
)

# -------------------- EXPORT (NO EDITS NEEDED) --------------------

library(jsonlite)
data <- read.csv(input_csv, check.names = FALSE, na.strings = c("", "NA", "NaN"),
                 stringsAsFactors = FALSE)

# Select only declared variables; sort by date.
stopifnot(product_type %in% c("timeseries", "summary"),
          nrow(data) > 0, !anyDuplicated(names(data)),
          all(c("date", names(variables)) %in% names(data)),
          primary_variable %in% names(variables),
          !any(c("date", "period_end") %in% names(variables)))

parse_date <- function(x) {
  d <- as.Date(x, format = "%Y-%m-%d")
  if (anyNA(d) || any(format(d, "%Y-%m-%d") != as.character(x)))
    stop("Use YYYY-MM-DD dates.")
  d
}

dates <- parse_date(data$date)
data <- data[order(dates), , drop = FALSE]
dates <- sort(dates)
if (anyDuplicated(dates)) stop("Dates must be unique.")

# Infer inclusive interval ends. Monthly dates must be the first of each month.
if (temporal_resolution == "monthly") {
  stopifnot(all(format(dates, "%d") == "01"))
  ends <- as.Date(format(dates + 32, "%Y-%m-01")) - 1L
} else if (temporal_resolution == "annual") {
  stopifnot(all(format(dates, "%m-%d") == "01-01"))
  ends <- as.Date(paste0(format(dates, "%Y"), "-12-31"))
} else if (temporal_resolution == "weekly") {
  ends <- dates + 6L
} else if (temporal_resolution %in% c("daily", "irregular")) {
  ends <- dates
} else if (temporal_resolution %in% c("seasonal", "period")) {
  if (!"period_end" %in% names(data)) stop("Supply a period_end CSV column.")
  ends <- parse_date(data$period_end)
  if (temporal_resolution == "period") stopifnot(nrow(data) == 1L)
} else stop("Unknown temporal_resolution.")

# Explicit interval ends are allowed for irregular records.
if (temporal_resolution == "irregular" && "period_end" %in% names(data))
  ends <- parse_date(data$period_end)
if ("period_end" %in% names(data) &&
    temporal_resolution %in% c("daily", "weekly", "monthly", "annual"))
  stopifnot(all(parse_date(data$period_end) == ends))
stopifnot(all(ends >= dates))
if (length(dates) > 1L && any(dates[-1L] <= head(ends, -1L)))
  stop("Date intervals overlap.")

records <- data.frame(date = format(dates, "%Y-%m-%d"),
                      data[names(variables)], check.names = FALSE)
if (temporal_resolution %in% c("seasonal", "period") ||
    (temporal_resolution == "irregular" && "period_end" %in% names(data)))
  records$period_end <- format(ends, "%Y-%m-%d")

if (any(vapply(records, function(x) is.numeric(x) && any(is.infinite(x)), logical(1))))
  stop("Infinite values are not allowed. Use NA for missing values.")

# Build the same 10 required fields used by every MEUS indicator.
product <- list(
  schema_version = "1.0.0",
  indicator = indicator,
  product_type = product_type,
  region = region,
  source = source,
  period = list(start = format(min(dates), "%Y-%m-%d"),
                end = format(max(ends), "%Y-%m-%d")),
  temporal_resolution = temporal_resolution,
  primary_variable = primary_variable,
  variables = variables,
  data = records
)
if (variant != "default") product$variant <- variant

# Standard filename; no fixed reporting year or product count.
filename <- paste0(paste(gsub(":", "__", region, fixed = TRUE),
                         indicator, variant, product_type,
                         product$period$start, product$period$end,
                         sep = "__"), ".json")
dir.create(output_dir, recursive = TRUE, showWarnings = FALSE)
path <- file.path(output_dir, filename)
write_json(product, path, auto_unbox = TRUE, dataframe = "rows",
           na = "null", digits = NA, pretty = TRUE)
message("Saved: ", path, " (ready for central MEUS validation)")
