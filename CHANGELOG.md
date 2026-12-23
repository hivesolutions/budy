# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

* Store pickups run by budy, sourcing the items from the stock of the shops, with optional Omni transfers, printable tags with barcodes, scanning on arrival, hand-over by code, reminders and expiry - [#57](https://github.com/hivesolutions/budy/issues/57)
* Store pickups in the admin, with a board of their stages, a tracking page per pickup, barcode scanning, tags printed straight to the label printers of the shops and shop accounts limited to their own pickups - [#59](https://github.com/hivesolutions/budy/issues/59)
* Store pickup tags for 4 x 6 in labels, with Data Matrix codes, the logo of the brand, handling hints and a Portuguese version - [#59](https://github.com/hivesolutions/budy/issues/59)
* Sync of a single product from Omni on demand, with its images, stock, prices and, optionally, its sizes - [#96](https://github.com/hivesolutions/budy/issues/96)
* Store pickup notifications by email and SMS, with the pickup code, the store and the deadline, and the log of what was sent to the customer in the admin - [#58](https://github.com/hivesolutions/budy/issues/58)

### Changed

* Tests organized in the same directory structure as the code they cover
* Python 3.15 in the continuous integration pipeline
* Releases built on Python 3.15
* Titles in the steps of the CI workflows

### Fixed

* Products no longer left with only some of their images when their sync from Omni fails halfway - [#96](https://github.com/hivesolutions/budy/issues/96)
* Sizes created by hand no longer removed by the sync from Omni
* Stock of a product sold while its images are synced from Omni no longer put back
* Sync from Omni no longer stopped by a single product that fails, only by several in a row or when the products of the store can't be listed
* Products and sizes renamed in Omni no longer created without stock and prices

## [0.20.1] - 2026-12-17

### Fixed

* Names with letters such as ø, è, ñ or ß creating slugs with encoded characters instead of plain letters, through Appier 1.47.4 - [#294](https://github.com/hivesolutions/ustore-neo/issues/294)

## [0.20.0] - 2026-12-16

### Added

* Optional shared code to authenticate the Easypay payment notifications

### Fixed

* Easypay payment notifications marking an order as paid without Easypay confirming the payment, through Easypay API 0.3.12
* Malformed Easypay payment notifications failing with a server error, through Easypay API 0.3.12

## [0.19.0] - 2026-12-15

### Added

* New admin with the sales of the last day, the orders that need action, the products low on stock, the orders list with its tabs and search, and the order page - [#55](https://github.com/hivesolutions/budy/issues/55)
* Order counts and daily sales figures for the administrators, through the API - [#55](https://github.com/hivesolutions/budy/issues/55)

### Changed

* Faster counts of the paid orders not yet in Omni, as shown in the new admin

## [0.18.5] - 2026-12-09

### Fixed

* Creating a bag through the API failing with a server error, now an operation reserved to administrators
* Product lists and related products making one database query per image and per brand, through Appier 1.47.2

## [0.18.4] - 2026-12-09

### Fixed

* Adding an oversold product to the bag failing with a server error
* Adding a product to the bag without its size or with an invalid quantity failing with a server error instead of a clear message
* Importing an order into Seeplus failing without the reason Seeplus gives for rejecting it

## [0.18.3] - 2026-12-08

### Fixed

* Social login pages failing with a server error instead of not found when their provider is not set up, through Appier Extras 0.27.3
* Permission check when linking and unlinking the global social accounts, through Appier Extras 0.27.3
* Unlinking GitHub from an account clearing its Twitter link instead, through Appier Extras 0.27.3
* Social unlink and sign in requests failing with a server error or redirecting outside the app, through Appier Extras 0.27.3

## [0.18.2] - 2026-12-08

### Fixed

* Database queries and outbound calls of the background work no longer starting Sentry traces of their own, through Appier Extras 0.27.2 - [#50](https://github.com/hivesolutions/appier-extras/issues/50)

## [0.18.1] - 2026-12-08

### Changed

* Image built on Python 3.14 (Alpine), lighter and with the traces sent to Sentry - [#50](https://github.com/hivesolutions/appier-extras/issues/50)

## [0.18.0] - 2026-12-07

### Added

* Errors, traces and logs sent to Sentry when its DSN is set - [#50](https://github.com/hivesolutions/appier-extras/issues/50)

## [0.17.0] - 2026-12-05

### Changed

* Paid orders imported into Omni right after their payment, in a cycle of their own apart from the slower product sync - [#67](https://github.com/hivesolutions/budy/issues/67)

## [0.16.0] - 2026-12-05

### Added

* Support for connecting to Omni with an access token, such as the never-expiring one of a service account, instead of a username and password - [hivesolutions/omni-api#29](https://github.com/hivesolutions/omni-api/issues/29)

## [0.15.0] - 2026-12-05

### Added

* Automatic import into Omni of the orders once paid, with their invoice or money sale slip by the invoice threshold of Omni, behind a setting - [#65](https://github.com/hivesolutions/budy/issues/65)

### Fixed

* Import into Omni of an order that can't be invoiced refused before its sale is created, leaving no sale behind in Omni - [#65](https://github.com/hivesolutions/budy/issues/65)
* Marking an order as paid from the store orders page restricted to the accounts of that store - [#65](https://github.com/hivesolutions/budy/issues/65)

## [0.14.0] - 2026-10-14

### Added

* Notes for the store in orders, sent to Omni in the notes of the sale - [#193](https://github.com/hivesolutions/ustore-neo/issues/193)

## [0.13.1] - 2026-10-14

### Fixed

* Boot failure of orders collections at the MongoDB limit of 64 indexes, by no longer indexing the money values of bundles

## [0.13.0] - 2026-10-14

### Added

* Gift slip option in orders, sent to Omni in the notes of the sale

### Changed

* Skipped MongoDB tests in CI for Python images whose base system no longer receives updates

## [0.12.2] - 2026-05-31

### Fixed

* Writing of payment data files when running the container as a non-root user

## [0.12.1] - 2026-05-31

### Changed

* Bumped base versions of dependencies

## [0.12.0] - 2026-05-31

### Added

* Easypay diagnostics links in the admin under a Payments section

## [0.11.2] - 2026-05-31

### Fixed

* Paging of a customer's orders listing that could keep returning the same results

## [0.11.1] - 2026-04-29

### Changed

* Bump appier-extras version

## [0.11.0] - 2026-04-29

### Added

* `By Product` parameter on the `Inventory Report` and `Inventory PDF` links that re-sorts the report rows by product SKU and swaps the `Product Reference` and `Order Reference` columns

## [0.10.3] - 2026-04-27

### Changed

* Bump dependencies

## [0.10.2] - 2026-04-27

### Changed

* Documented the `BUDY_HEADLESS_URL` and `BUDY_HEADLESS_KEY` configuration variables under a new `Headless` section in `README.md`
* Bumped base versions of dependencies

## [0.10.1] - 2026-04-24

### Changed

* Inventory and order reports now render a `-` placeholder for unset gender, size and other optional fields instead of the literal `None`
* Added `@page` margins to the report print stylesheet so PDF output keeps proper padding around content and page number footer

## [0.10.0] - 2026-04-24

### Added

* Inventory HTML report for selected orders at `/api/orders/inventory`, available from the admin via the "Inventory Report" context link
* Per-order HTML report at `/api/orders/<id>/report`, available from the admin via the "Report" link and cross-linked from the inventory report rows
* Inventory PDF export at `/api/orders/inventory.pdf` that renders the inventory report via the Headless service and streams the resulting PDF inline; admin-only and reachable via the new "Inventory PDF" context link. Requires `BASE_URL`, `BUDY_HEADLESS_URL` and `BUDY_HEADLESS_KEY` configuration
* Reusable `report/base.html.tpl` template with a typographic, mailog-inspired look and a dedicated `report.css` stylesheet
* A4 portrait print stylesheet for the inventory report, with a per-row tick box column, repeating table header and `Page X of Y` numbering
* `scripts/load_inventory_demo.py` utility for populating a local Budy instance with sample products and orders to exercise the inventory report
* Packaging of the `static/css`, `templates/report` assets via `setup.py`
* Support for Python 3.13 and 3.14 in CI

### Changed

* Upgraded `actions/checkout` from v4 to v6 in CI workflows
* Updated black check and setup.py test conditions to Python 3.14
* Replaced `setup.py sdist bdist_wheel` with `python -m build` in deploy workflow
* Replaced `twine wheel` dependency with `twine build` in deploy workflow

## [0.9.0] - 2025-12-02

### Fixed

* Added `global_discount_vat` reference to the sale

## [0.8.29] - 2025-06-28

### Fixed

* Removed `unlimited` field from the create percentage API endpoint

## [0.8.28] - 2025-06-18

### Added

* Support for use listing in Voucher API

### Changed

* Naming of `VoucherUse` into `VoucherUsage`

## [0.8.27] - 2025-06-17

### Added

* Major voucher improvements

## [0.8.26] - 2025-06-14

### Added

* Support for key based authentication

## [0.8.25] - 2025-06-14

### Added

* Support for more API methods in Voucher API

### Changed

* Bumped dependencies

## [0.8.24] - 2025-06-03

### Fixed

* Bumped dependencies

## [0.8.23] - 2025-06-03

### Fixed

* Bumped dependencies

## [0.8.22] - 2025-04-11

### Fixed

* Issue with multiple lines with different attributes for same merchandise not accounting properly for quantity - [#41](https://github.com/hivesolutions/budy/issues/41)

## [0.8.21] - 2025-03-02

### Added

* Support for Stripe Klarna payment method

## [0.8.20] - 2025-02-18

### Fixed

* Version number for the package

## [0.8.19] - 2025-02-18

### Fixed

* Relative redirect fix when using a `next` param

## [0.8.18] - 2025-01-03

### Changed

* Bumped easypay-api dependency

## [0.8.17] - 2025-01-03

### Fixed

* Issue with cancel for mbway

## [0.8.16] - 2025-01-03

### Added

* Support for payment entity information (`BUDY_PAYMENT_ENTITY`) in `Order`

## [0.8.15] - 2025-01-03

### Added

* Support for capture info

## [0.8.14] - 2025-01-03

### Fixed

* Added more customer info to MBWay

## [0.8.13] - 2025-01-03

### Fixed

* Issues with the processing of MBWay

## [0.8.12] - 2025-01-03

### Changed

* Minimal support for MBWay

## [0.8.11] - 2024-12-31

### Added

* Additional validation to status changed in order for Seeplus, more pedantic
* Support for Easypay V2 integration

### Changed

* Made code compliant with black

## [0.8.10] - 2024-01-04

### Changed

* Bumping Appier version

## [0.8.9] - 2023-12-23

### Changed

* Added the `store` field to the "To Store" views

## [0.8.8] - 2023-12-23

### Added

* New views for "To Store" and "To Store Paid" handling

## [0.8.7] - 2023-12-23

### Added

* Support for automatic fill of Seeplus fulfillment and delivery data

## [0.8.6] - 2023-12-13

### Added

* Support for `fix_lines_s()` in `Bundle`

## [0.8.5] - 2023-06-29

### Fixed

* Bumped `appier` version

## [0.8.4] - 2023-06-01

### Added

* Support for `Mechandise` level import in Seeplus

## [0.8.3] - 2023-05-31

### Changed

* Bumped appier

## [0.8.2] - 2023-05-30

### Changed

* Bumped appier

## [0.8.1] - 2023-05-07

### Changed

* Unset of store by default when doing new shipping address

## [0.8.0] - 2023-05-03

### Added

* Support for `None` values in `Order` decrement inventory
* Support for the `store` API endpoints
* Support for the `set_store()` method in `Order`

## [0.7.13] - 2023-04-21

### Added

* Support for auto-decrement of stock on payment of `Order` using the `inventory_decremented` flag

## [0.7.12] - 2023-03-31

### Added

* Support for log of states in Seeplus update operation

## [0.7.11] - 2023-03-21

### Fixed

* Made part of the customer options optional in `Order`

## [0.7.10] - 2023-03-20

### Added

* Support for the `key` and `token` field for the secret key values

## [0.7.9] - 2023-03-20

### Fixed

* Validation of Seeplus integration

## [0.7.8] - 2023-03-20

### Fixed

* Variable naming typo

## [0.7.7] - 2023-03-20

### Added

* Support for Seeplus Order import operation
* Support for Webhook like update call from Seeplus at POST `/api/seeplus/update`
* Support for the `X-Seeplus-Key` authentication model

## [0.7.6] - 2022-08-29

### Added

* Support for merging of sale lines for same merchandise object ID in `import_omni()`

### Changed

* Support for observations in quote operation

## [0.7.5] - 2022-08-17

### Added

* Support for merging of sale lines for same merchandise object ID in `import_omni()`

## [0.7.4] - 2022-08-12

### Changed

* Removed `phone` from mandatory fields in product quote

## [0.7.3] - 2022-08-11

### Fixed

* Orderable quantity fix

## [0.7.2] - 2022-08-05

### Changed

* Usage of the `prefix` param in `url_for` avoiding possible race conditions

### Fixed

* Added "hack" to force `quantity_hand` greater than zero in orderable scenarios

## [0.7.1] - 2022-06-25

### Added

* Better logging support for the sync operation

## [0.7.0] - 2022-06-25

### Added

* Support for more information in order notes
* New `product.quote` and `product.quote.confirmation` events added

## [0.6.3] - 2021-05-03

### Fixed

* Python 3 syntax issue

## [0.6.2] - 2021-05-03

### Added

* Support for more information in order notes

## [0.6.1] - 2021-07-05

### Added

* Optional `OrderLine` attributes import as sale line metadata on Omni

## [0.6.0] - 2021-07-05

### Added

* Support for `features` in the `Product` model

### Changed

* Changed default value of `sync_prices` to `True` in `Order.import_omni_s`

## [0.5.1] - 2021-03-15

### Added

* Usage of discount operation for price setting in Omni `Order` import

## [0.5.0] - 2021-03-14

### Added

* Support for the `invoiced` state at the `Order` model
* Storage of `company_product_code` inside `Product` and `Measurement` on import data
* Support for price fixing on Omni import

## [0.4.2] - 2021-02-25

### Fixed

* Another version related issue

## [0.4.1] - 2021-02-25

### Fixed

* Small issue with pypi release

## [0.4.0] - 2021-02-25

### Added

* The field `title` to the `Group` model

## [0.3.4] - 2021-02-24

### Added

* Support for heuristic to determine the best name for account creation in Omni import

## [0.3.3] - 2021-02-24

### Fixed

* Issue related with bad import of Omni regarding `merchandise`

## [0.3.2] - 2021-02-21

### Added

* Support for gender and birth date integration in Omni orders
* Omni sale identified stored in order's metadata
* Support for notes metadata append, referencing budy order in Omni's money sale slip

### Changed

* Default payment method on Omni import to `CardPayment`

## [0.3.1] - 2021-02-21

### Added

* Support for gift wrap and shipping in import operation

## [0.3.0] - 2021-02-21

### Added

* More description to the status page
* Automatic VAT number update for customer upon Omni import
* Support for invoice issue in Omni import
* "Marking" of `Order` entity with metadata related to the Omni import

## [0.2.1] - 2021-02-20

### Added

* City and country support in Omni order import

## [0.2.0] - 2021-02-20

### Added

* Support for order importing in Omni
