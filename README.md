<p align="center">
  <img src="assets/MEUS.png" alt="MEUS Logo" width="300">
</p>

# Marine Ecosystems of the United States

The **Marine Ecosystems of the United States (MEUS)** report provides a national-scale view of how U.S. marine ecosystems are changing, where those changes are occurring, and what they may mean for living marine resources and fisheries. MEUS brings together environmental, oceanographic, and ecological information to describe changing conditions across U.S. marine ecosystems, providing a consistent national framework for understanding ecosystem change from year to year. The result is a national ecosystem status report that connects observations and indicators to the places, processes, and living resources they describe.

## About this Repository

This repository supports the collaborative development, documentation, and reproducibility of MEUS indicators. It provides a common framework for developing indicators across scientific disciplines, geographic regions, and programming languages.

## Repository Structure

| Directory | Contents |
| --------- | -------- |
| [assets/](assets/) | MEUS logos and supporting graphics |
| [schema/](schema/) | Standardized MEUS data specifications and example JSON files |
| [indicators/](indicators/) | Indicator development scripts, methods, and documentation |
| [tools/](tools/) | Reusable tools and templates for data processing and visualization |
| [regions/](regions/) | Standard geographic boundaries used in MEUS |
| [website/](website/) | Quarto-based project website and technical documentation |

## Indicator Development

MEUS supports indicator development in both R and Python, as well as other programming languages where appropriate.

Contributors are encouraged to:

- Document data sources, methods, and processing steps.
- Organize indicator-specific code within the `indicators/` directory.
- Follow the MEUS data schema for standardized indicator outputs.
- Use shared geographic boundaries where applicable.
- Provide reproducible workflows and small example datasets where possible.

Large source datasets and generated products should generally be maintained outside this repository, with access and retrieval instructions documented in the associated indicator directory.

## Contributing

This repository is under active development. Contributions, ideas, and technical discussions are welcome through GitHub Issues and Pull Requests.

---

## Disclaimer

This repository is a scientific product and is not official communication of the National Oceanic and Atmospheric Administration, or the United States Department of Commerce. All NOAA GitHub project content is provided on an ‘as is’ basis and the user assumes responsibility for its use. Any claims against the Department of Commerce or Department of Commerce bureaus stemming from the use of this GitHub project will be governed by all applicable Federal law. Any reference to specific commercial products, processes, or services by service mark, trademark, manufacturer, or otherwise, does not constitute or imply their endorsement, recommendation or favoring by the Department of Commerce. The Department of Commerce seal and logo, or the seal and logo of a DOC bureau, shall not be used in any manner to imply endorsement of any commercial product or activity by DOC or the United States Government.

## License

This content was created by U.S. Government employees as part of their official duties. This content is not subject to copyright in the United States (17 U.S.C. §105) and is in the public domain within the United States of America. Additionally, copyright is waived worldwide through the CC0 1.0 Universal public domain dedication.

See [LICENSE](LICENSE) for additional information.
