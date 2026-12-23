# [Budy](http://budy.hive.pt)

Simple E-commerce infra-structure, able to provide a simple experience equivalent to that
of platforms like [Shopify](http://www.shopify.com).

## Design

The main goal of the project is to provide a simple platform for e-commerce that does not
take care of all the transactional details like:

* [ACID](http://en.wikipedia.org/wiki/ACID) compliant transactions/operations
* Financial secure transactions
* Secure customer data

## Unit Testing

Test driven development should be a concern on the development of the Budy infra-structure
so that all the use cases are proper validated before implementation.

Code coverage of at least 75% of the code base should be considered a priority.

## Configuration

### General

| Name                       | Type   | Description                                                                                                                                                                                                                                                                                                                                                                                                                                                                             |
| -------------------------- | ------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **BUDY_CURRENCY**          | `str`  | The currency to be "forced" for financial operations, this value is not set by default an automatic algorithm is used instead, to determine the best possible match for the currency to be used, use this value only for situations where binding a currency value is required (defaults to `None`).                                                                                                                                                                                    |
| **BUDY_ORDER_REF**         | `str`  | Defines the template to be used for order reference number generation (defaults to `BD-%06d`).                                                                                                                                                                                                                                                                                                                                                                                          |
| **BUDY_DISCOUNT**          | `str`  | String with the definition of the lambda function to be called for calculus of the discount value for a bundle (bag or order) the arguments provided are the discountable, taxes, quantity and bundle and the return value should be a valid float value for the discount (defaults to `None`).                                                                                                                                                                                         |
| **BUDY_JOIN_DISCOUNT**     | `bool` | If both the voucher and the base discount values should be applied at the same time for an order and/or bag or if instead only the largest of both should be used (defaults to `True`).                                                                                                                                                                                                                                                                                                 |
| **BUDY_FULL_DISCOUNTABLE** | `bool` | If the discountable value (value eligible to be discounted) should use the sub total amount including lines with line level discount together with the shipping costs, meaning that an end customer may not pay the shipping costs at all (if the discount covers that value) and also benefit from double discount (line and global level) or if otherwise only the sub total with no line level discount (and without shipping costs) is eligible for discount (defaults to `False`). |
| **BUDY_SHIPPING**          | `str`  | String with the definition of the lambda function to be called for calculus of the shipping costs for a bundle (bag or order) the arguments provided are the sub total, taxes, quantity and bundle and the return value should be a valid float value for the shipping costs (defaults to `None`).                                                                                                                                                                                      |
| **BUDY_JOIN_SHIPPING**     | `bool` | If both the order and/or bag static shipping value and the order and/or bag dynamic shipping value should be summed to calculate the total shipping cost or if instead only the largest of both should be used (defaults to `True`).                                                                                                                                                                                                                                                    |
| **BUDY_TAXES**             | `str`  | String with the definition of the lambda function to be called for calculus of the taxes for a bundle (bag or order) the arguments provided are the sub total, taxes, quantity and bundle and the return value should be a valid float value for the total taxes (defaults to `None`).                                                                                                                                                                                                  |
| **BUDY_JOIN_TAXES**        | `bool` | If both the order and/or bag line taxes (static) and the dynamic order and/or bag taxes should be summed to calculate the total taxes or if instead only the largest of both should be used (defaults to `True`).                                                                                                                                                                                                                                                                       |
| **STORE_LOGO**             | `str`  | The URL of the logo of the store (eg: the one of its brand), a PNG or JPEG image, printed in black at the top of the tags of the pickups, unless `PICKUP_TAG_LOGO` sets another one for them (defaults to `None`).                                                                                                                                                                                                                                                                      |
| **SENTRY_DSN**             | `str`  | The DSN of the Sentry project that receives the errors, traces and logs of Budy, the other `SENTRY_*` settings are described in the Appier Extras configuration (defaults to `None`).                                                                                                                                                                                                                                                                                                   |

### Payments

| Name                       | Type    | Description                                                                                                                                                                                                                                                            |
| -------------------------- | ------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **BUDY_PAYMENT_PROVIDERS** | `list`  | The list of payment providers that are going to be loaded in the Budy instance (defaults to `["stripe", "easypay_v2", "paypal", "stripe_sca"]`).                                                                                                                       |
| **BUDY_PAYMENT_ENTITY**    | `str`   | The name of the entity (as a description) that is going to be show to the customer, this is used for payments as MBWay (defaults to `None`).                                                                                                                           |
| **BUDY_STRIPE_LEGACY**     | `bool`  | If the legacy mode (old Stripe API no credit card sources) should be used (defaults to `False`).                                                                                                                                                                       |
| **BUDY_3D_SECURE**         | `bool`  | If the [3-D Secure](https://en.wikipedia.org/wiki/3-D_Secure) mode should be enabled for cards that require or support that mode of execution, note that "normal" card execution mode will be applied for cards that do not support this method (defaults to `False`). |
| **BUDY_3D_ENSURE**         | `bool`  | If the [3-D Secure](https://en.wikipedia.org/wiki/3-D_Secure) mode is enabled, forces all the credit card operations to be performed using the 3-D Secure approach (defaults to `False`).                                                                              |
| **BUDY_MB_WARNING**        | `float` | The amount of time (in seconds) until a Multibanco reference warning is sent (defaults to `172800`).                                                                                                                                                                   |
| **BUDY_MB_CANCEL**         | `float` | The amount of time (in seconds) until a Multibanco reference is canceled due to lack of payment (defaults to `259200`).                                                                                                                                                |
| **EASYPAY_CODE**           | `str`   | If provided offers a way to ensure shared code authentication in Easypay notification calls, using the code set in the Easypay backoffice (defaults to `None`).                                                                                                        |

### Headless

| Name                  | Type  | Description                                                                                                                                                                                                                                                                     |
| --------------------- | ----- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **BUDY_HEADLESS_URL** | `str` | The base URL of the Headless service used to render the inventory report and the tags of the pickups into PDF documents (defaults to `https://headless.bemisc.com`).                                                                                                            |
| **BUDY_HEADLESS_KEY** | `str` | The shared key used to authenticate with the Headless service when requesting the PDF rendering of the inventory report and of the tags of the pickups, required for the `/api/orders/inventory.pdf` and `/api/pickups/<id>/tag.pdf` endpoints to operate (defaults to `None`). |

### Omni Bot

| Name                        | Type   | Description                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      |
| --------------------------- | ------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| **OMNI_BOT_ENABLED**        | `bool` | If the Omni bot should be enabled at startup.                                                                                                                                                                                                                                                                                                                                                                                                                                                    |
| **OMNI_BOT_STORE**          | `int`  | Object ID of the store that is going to be used for the sync and import operations.                                                                                                                                                                                                                                                                                                                                                                                                              |
| **OMNI_BOT_SHIPPING**       | `int`  | Object ID of the shipping service that is going to be used for the sync and import operations.                                                                                                                                                                                                                                                                                                                                                                                                   |
| **OMNI_BOT_GIFT_WRAP**      | `int`  | Object ID of the gift wrap service that is going to be used for the sync and import operations.                                                                                                                                                                                                                                                                                                                                                                                                  |
| **OMNI_BOT_RECORDS**        | `int`  | The number of records to be retrieved per each remote API call.                                                                                                                                                                                                                                                                                                                                                                                                                                  |
| **OMNI_BOT_IMPORT**         | `bool` | If the orders paid from then on should be imported into Omni, with their invoice or money sale slip (by the invoice threshold of Omni). The import runs in a cycle of its own of the Omni bot (every `OMNI_BOT_IMPORT_TIMEOUT` and right after each payment), so it needs `OMNI_BOT_ENABLED` on the instance that runs it, and the orders paid while the bot is off are imported once it runs. Reading the threshold needs the `foundation.configuration.show` scope (or an Omni admin session). |
| **OMNI_BOT_IMPORT_TIMEOUT** | `int`  | The time (in seconds) between the runs of the import of the paid orders into Omni, apart from the sync of the products, that runs every `SCHEDULER_TIMEOUT` (defaults to `900`).                                                                                                                                                                                                                                                                                                                 |
| **OMNI_BOT_ATTEMPTS**       | `int`  | The number of attempts to import an order into Omni before its automatic import is given up, a failed import being retried no sooner than the next import cycle (defaults to `5`).                                                                                                                                                                                                                                                                                                               |

A single product, already imported from Omni, can be synced right away with the Sync Omni operation of the product in the admin, apart from the sync of the complete catalogue. It brings the information, images, stock and prices of the product, and the ones of the sizes that Budy already has (Sizes, set by default), the stock and prices of a product with sizes being the ones of its sizes. A new size, or one whose code or product changed in Omni, is left to the sync of the catalogue.

The stock and prices come from the `OMNI_BOT_STORE` store. The stock and base prices are kept when that store doesn't list the product, with its current discount in Omni still applied to them. The product is locked meanwhile (with MongoDB), a second sync of it being refused and the one of the catalogue skipping it until its next run.

### Tracking Bot

| Name                     | Type   | Description                                                                       |
| ------------------------ | ------ | --------------------------------------------------------------------------------- |
| **TRACKING_BOT_ENABLED** | `bool` | If the Tracking bot should be enabled at startup.                                 |
| **TRACKING_BOT_WINDOW**  | `int`  | The window (in seconds) to look back in terms of orders (older orders tolerance). |

### Pickups

| Name                        | Type    | Description                                                                                                                                                                                                                                                                                                                                                                                                                                                               |
| --------------------------- | ------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **PICKUP_ENABLED**          | `bool`  | If the store pickups of the orders paid from then on should be run by Budy, creating the pickup of every paid order with a store and sourcing its items from the stock of the stores, each store being mapped to its Omni store by the `omni_id` of its meta (a number), a pickup that fails to be created (eg: with an invalid `omni_id`) not failing the payment, to be created by hand (Create Pickup) once fixed (defaults to `False`).                               |
| **PICKUP_BOT_ENABLED**      | `bool`  | If the Pickup bot should be enabled at startup, sending the reminders of the pickups ready at the stores (as the `pickup.reminder` and `pickup.last_call` events, delivered to the customers by the notifications set for them) and expiring the ones not collected in time.                                                                                                                                                                                              |
| **PICKUP_FULFILMENT_STORE** | `int`   | The ID of the Store that dispatches the items of a pickup whose store doesn't hold them all, in case it holds them, the (enabled) store with the most stock of them dispatching them otherwise, and a pickup whose items no single store holds waiting for its source to be assigned by hand (Assign Source), the stock of the store into which the sales are imported (`OMNI_BOT_STORE`) being the stock on hand of the products (defaults to `None`).                   |
| **PICKUP_TRANSFER**         | `bool`  | If the dispatch of a pickup creates an Omni transfer of its items from the source store to the pickup store (with its transport slip and ATCUD on the tag), for when the sale of the order is made later in the pickup store, instead of the items being just carried to it, as the sale of the order imported into Omni (with `OMNI_BOT_IMPORT`, or by hand) already takes their stock, a pickup being made ready only once its order is imported (defaults to `False`). |
| **PICKUP_WINDOW_DAYS**      | `float` | The number of days a pickup ready at the store waits to be collected before it expires (at the end of the last one), its order being canceled, to be refunded by hand, and its items returned to the source store by an Omni transfer (with `PICKUP_TRANSFER`), or by hand otherwise (defaults to `10`).                                                                                                                                                                  |
| **PICKUP_REMINDER_DAYS**    | `list`  | The number of days after which the reminder and then the last call of a pickup ready at the store are sent, separated by `;` (defaults to `3;8`).                                                                                                                                                                                                                                                                                                                         |
| **PICKUP_TAG_LOGO**         | `str`   | The URL of the logo printed at the top of the tags of the pickups, a PNG or JPEG image (printed in black), the logo of the store (`STORE_LOGO`) being printed when not set (defaults to `None`).                                                                                                                                                                                                                                                                          |
| **PICKUP_TAG_LOCALE**       | `str`   | The language of the texts of the tags of the pickups (eg: `pt_pt` for Portuguese), the names of the stores, of the items and of the customers being printed as they are (defaults to `en_us`).                                                                                                                                                                                                                                                                            |
| **NEXMO_API_KEY**           | `str`   | The API key of the Nexmo (Vonage) account that sends the SMS of the pickups, required to send them (defaults to `None`).                                                                                                                                                                                                                                                                                                                                                  |
| **NEXMO_API_SECRET**        | `str`   | The API secret of the Nexmo (Vonage) account that sends the SMS of the pickups, required to send them (defaults to `None`).                                                                                                                                                                                                                                                                                                                                               |

Each store is mapped through its meta: `omni_id` (the object ID of its Omni store, used to source and transfer the items of the pickups), `print_node` (the Colony Print node that prints the tags of the parcels it packs), `print_printer` (the printer of the node, its default one when not set) and `code` (the short code of the store, eg: `NSH`, printed big on the tags of the parcels it receives, the number at the start of its name, eg: `09` for `09-NorteShopping`, being printed when not set). An admin account with a `store` in its meta (the ID of a store) is a shop account, that only sees and works the pickups of its store, the ones it hosts and the ones it sends, through a role with only the `admin` token, as an account with every permission (eg: of the admin type) still reaches the pickups of every store through the models of the admin.

The customer of a pickup is notified through the events set in the admin (Events), each with its handler (eg: `http` or `mailme` for the email and `nexmo` for the SMS):

| Event                | Description                                                                                  |
| -------------------- | -------------------------------------------------------------------------------------------- |
| **pickup.ready**     | The pickup is ready to be collected at the store, with the pickup code.                      |
| **pickup.reminder**  | The first reminder of a ready pickup, sent by the Pickup bot (or by hand).                   |
| **pickup.last_call** | The last reminder of a ready pickup, before it expires, sent by the Pickup bot (or by hand). |
| **pickup.collected** | The pickup was handed over to the customer.                                                  |

The arguments of an event may use the values of its `params`: `receiver` (the email of the order), `phone` (the mobile number in the billing address of the order, with its dial prefix), `code` (the pickup code), `store` (the name of the store, with neither its number nor accents), `deadline` (the last day to collect the pickup, eg: `02/01/2027`), `order` and `pickup`. The email is the one that the store has for the event, none being sent for an event that it has no email for (eg: uStore Neo only has the ones of the pickups with `USTORE_EMAIL_REVAMP`), while a customer with no mobile number only gets the pickup code by email. A single `pickup.*` event sends the email of all of them, while each SMS has an event of its own, with its `sender`, `receiver` and `text` (eg: the one of `pickup.ready`):

```json
{
    "sender": "Loja",
    "receiver": "{params[phone]}",
    "text": "A encomenda {params[order][reference]} esta pronta em {params[store]}. Codigo {params[code]}, ate {params[deadline]}."
}
```

The text of an SMS should have no accents, as the letters that are not in the GSM alphabet (eg: `ã` or `ç`) may not reach the customer as written. No SMS is sent to a customer with no mobile number in the order, or with one with no dial prefix in an address out of Portugal.

### Printing

| Name               | Type  | Description                                                                                                                                                          |
| ------------------ | ----- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **PRINT_BASE_URL** | `str` | The base URL of the Colony Print service that prints the tags of the pickups straight to the label printers of the stores (defaults to `https://print.bemisc.com/`). |
| **PRINT_KEY**      | `str` | The secret key used to authenticate with the Colony Print service, required to print the tags of the pickups through it (defaults to `None`).                        |

### Seeplus

| Name                      | Type  | Description                                                                                   |
| ------------------------- | ----- | --------------------------------------------------------------------------------------------- |
| **SEEPLUS_ORIGIN**        | `str` | The origin token to be used in Seeplus integration (defaults to: `63971c5c62bd0a62b956b4f3`). |
| **SEEPLUS_KEY**           | `str` | If provided offers a way to ensure shared key authentication in Seeplus Webhook update calls. |
| **SEEPLUS_FULFILMENT_ID** | `int` | The ID of the Store that will be used for the fulfilment of the orders.                       |

Seeplus and the store pickups run by Budy may be used side by side, as an order is run by one of them only: an order with a pickup in Budy is not imported into Seeplus, and an order imported into Seeplus is given no pickup.

## Admin UI

A React-based admin interface is available under `frontends/admin/` for running the store day to day, starting with the orders that need action and their pages, and the store pickups run by Budy. It's built with the components of the [Colony Print](https://github.com/hivesolutions/colony-print) admin.

```bash
cd frontends/admin
npm install
npm run build
```

The built assets are output to `src/budy/static/admin-ui/` and served at `/admin-ui` when the server is running, next to the current admin and signing in with its administrator accounts. The Docker image builds them on its own, as does the release of the package to PyPI.

The counts of its lists come from `GET /api/orders/count`, which takes the same filters as the lists of the admin API (e.g. `find_d=status:equals:paid`), and the figures of its home from `GET /api/orders/figures`, which sums the orders paid in a period of a month at most (`start` and `end`, in seconds) that were not canceled nor returned, with their sales per currency. Both require an administrator and apply the views of the roles of the account, as the lists do.

The store pickups are served by `/api/pickups`, as a board of the stages that need work and a list per stage, with the page of each pickup, its actions (from the dispatch to the hand-over by code) and the printing of its tag through Colony Print, or as a PDF when the shop has no label printer. A shop account (an administrator with a `store` in its meta) only sees and works the pickups of its shop. The barcodes of the tags, of the orders and of the transport slips are read by the scanners anywhere in the pages of the pickups, with no field to be focused, opening their pickup and receiving the parcels that arrive at the shop, the one of the account or the one that the back office is viewing as.

Its unit tests (under `frontends/admin/react/test/`) run with [Vitest](https://vitest.dev/), with their coverage measured by its `--coverage` option. They require Node.js 22.22 (or 24.15) and newer, as Vitest and jsdom do, and run on every push in the `Admin Workflow`.

```bash
cd frontends/admin
npm test
npm test -- --coverage
```

## License

Budy is currently licensed under the [Apache License, Version 2.0](http://www.apache.org/licenses/).

## Build Automation

[![Build Status](https://app.travis-ci.com/hivesolutions/budy.svg?branch=master)](https://travis-ci.com/github/hivesolutions/budy)
[![Build Status GitHub](https://github.com/hivesolutions/budy/workflows/Main%20Workflow/badge.svg)](https://github.com/hivesolutions/budy/actions)
[![Coverage Status](https://coveralls.io/repos/hivesolutions/budy/badge.svg?branch=master)](https://coveralls.io/r/hivesolutions/budy?branch=master)
[![PyPi Status](https://img.shields.io/pypi/v/budy.svg)](https://pypi.python.org/pypi/budy)
[![License](https://img.shields.io/badge/license-Apache%202.0-blue.svg)](https://www.apache.org/licenses/)
