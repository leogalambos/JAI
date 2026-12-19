# OpenText Fortify WebInspect product profile

Select `webinspect` within the Dynamic Application Security Testing Specialist
assignment when the declared scanner is OpenText Fortify WebInspect. Apply the
existing `dast-control-assurance` workflow and method. The OpenText Fortify DAST
product page and data sheets were consulted on 2026-12-19 along with the public
Fortify WebInspect 25.4.0 documentation index. Product-wide descriptions are
capability candidates, and support for an exact release and topology requires
that release's documentation.

## Documented capabilities and limits

- OpenText describes Fortify DAST as dynamic scanning of running applications,
  APIs and services. Its WebInspect product guidance describes workflow scanning
  using HAR files and scanning in MFA environments. These capabilities are
  subject to the concrete authentication and workflow, and their presence does
  not establish effective scan-session authentication or role coverage. The
  25.4.0 user guide states that testing login macros containing two-factor
  authentication is unsupported. Require independent validity observations for
  the chosen supported authentication mechanism.
- OpenText describes support for API testing, including REST, SOAP and API
  descriptions such as Swagger/OpenAPI. Verify other interface protocols,
  supported specification versions, client certificates, authentication schemes
  and limitations for the exact release and enabled components rather than
  extrapolating from the product family overview. For example, the 25.4.0 API
  scan overview describes GraphQL, gRPC and OData among supported scan routes,
  with platform limitations for gRPC and a planned removal of legacy SOAP
  scanning. Review protocol-specific constraints before accepting coverage.
- OpenText describes ScanCentral DAST as centralized DAST orchestration, with
  remote WebInspect sensors, on-demand, scheduled or CI/CD initiation, and REST
  integration. Distinguish standalone WebInspect, ScanCentral DAST and other
  delivery models, including actual licensing. The 25.4.0 user guide states that
  WebInspect Enterprise was discontinued after version 23.2.0 and directs users
  to ScanCentral DAST. Validate the applicable version
  of integration documentation, compatibility and capacity. No API endpoint or
  executable scan command is qualified by this profile.

## Deployment confirmation and evidence

Request exact WebInspect and ScanCentral DAST versions (if used), license and
sensor inventory, supported application/API technologies, approved template and
scope, scan identities and authentication method, MFA, certificate and trust
requirements, and documented macro or workflow handling. Ask whether the chosen
profile covers authenticated workflows and the required roles, how session loss
is detected, and how the supplied observations prove effective coverage.

Reconcile scanner and target connectivity, proxies, TLS, test data, target
readiness and approved deployment identity. Ask the authorized assessment team
for actual completion and validity observations, discovered interface inventory,
policy and settings revision, engine/sensor identity, sanitized finding evidence
and coverage limitations. Use the approved external scan operation for retesting.
Route an invalid result or missing coverage to the control owner rather than
interpreting it as a pass. Do not copy secret-bearing macros or HAR files into
unapproved evidence channels. Independent review, risk acceptance and release
remain with their designated authorities.

## Official sources

OpenText publicly available documentation, accessed 2026-12-19.

- [Fortify DAST product overview](https://www.opentext.com/products/fortify-webinspect)
- [Fortify DAST data sheet](https://www.opentext.com/media/data-sheet/opentext-fortify-dast-ds-en.pdf)
- [ScanCentral DAST data sheet](https://www.opentext.com/assets/documents/en-US/pdf/opentext-ds-scancentral-dast-en.pdf)
- [Fortify WebInspect 25.4.0 documentation index](https://www.microfocus.com/documentation/fortify-webinspect/2540/)
- [WebInspect Enterprise lifecycle, 25.4.0 user guide](https://www.microfocus.com/documentation/fortify-webinspect/2540/dast-ugd-html-25.4.0/Content/About_WebInspect_Enterprise.html)
- [Test login macros, 25.4.0 user guide](https://www.microfocus.com/documentation/fortify-webinspect/2540/dast-ugd-html-25.4.0/Content/TestLoginMacros.htm)
- [API scan overview, 25.4.0 user guide](https://www.microfocus.com/documentation/fortify-webinspect/2540/dast-ugd-html-25.4.0/Content/API_Scan_OV.htm)
- [API scan authentication, 25.4.0 user guide](https://www.microfocus.com/documentation/fortify-webinspect/2540/dast-ugd-html-25.4.0/Content/API_Scan_Auth.htm)
