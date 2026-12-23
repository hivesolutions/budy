#!/usr/bin/python
# -*- coding: utf-8 -*-

# Hive Budy
# Copyright (c) 2008-2024 Hive Solutions Lda.
#
# This file is part of Hive Budy.
#
# Hive Budy is free software: you can redistribute it and/or modify
# it under the terms of the Apache License as published by the Apache
# Foundation, either version 2.0 of the License, or (at your option) any
# later version.
#
# Hive Budy is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
# Apache License for more details.
#
# You should have received a copy of the Apache License along with
# Hive Budy. If not, see <http://www.apache.org/licenses/>.

__author__ = "João Magalhães <joamag@hive.pt>"
""" The author(s) of the module """

__copyright__ = "Copyright (c) 2008-2024 Hive Solutions Lda."
""" The copyright for the module """

__license__ = "Apache License, Version 2.0"
""" The license for the module """

import time
import traceback

import appier

import budy

from . import base

RECORDS = 100
""" The default value for the number of records that are
going to be retrieved per each HTTP request """

ATTEMPTS = 5
""" The default value for the maximum number of attempts to
import an order into Omni, after which its automatic import is
given up, leaving it to be imported by hand """

FAILURES = 5
""" The maximum number of products (or sub products) in a row that
may fail to be retrieved from Omni, being skipped until the next run,
after which the run is stopped, as Omni is most likely unavailable """


class OmniBot(base.Bot):
    def __init__(self, *args, **kwargs):
        base.Bot.__init__(self, *args, **kwargs)
        self.enabled = appier.conf("OMNI_BOT_ENABLED", False, cast=bool)
        self.store = appier.conf("OMNI_BOT_STORE", None, cast=int)
        self.records = appier.conf("OMNI_BOT_RECORDS", RECORDS)
        self.auto_import = appier.conf("OMNI_BOT_IMPORT", False, cast=bool)
        self.attempts = appier.conf("OMNI_BOT_ATTEMPTS", ATTEMPTS, cast=int)
        self.enabled = kwargs.get("enabled", self.enabled)
        self.store = kwargs.get("store", self.store)
        self.records = kwargs.get("records", self.records)
        self.auto_import = kwargs.get("auto_import", self.auto_import)
        self.attempts = kwargs.get("attempts", self.attempts)
        self.retry_delay = kwargs.get("retry_delay", 0.0)
        self.api = None

    def tick(self):
        if not self.enabled:
            return
        self.sync_products()
        self.fix_products()
        self.gc_products()

    def tick_import(self):
        if not self.enabled:
            return
        if not self.auto_import:
            return
        self.import_orders()

    def sync_products(self):
        self.logger.info("Starting Omni sync ...")
        self.sync_products_store()
        self.sync_products_db()
        self.sync_measurements_db()
        self.logger.info("Ended Omni sync")

    def fix_products(self):
        self.logger.info("Starting Omni fix ...")
        self.fix_products_db()
        self.fix_measurements_db()
        self.logger.info("Ended Omni fix")

    def gc_products(self):
        self.logger.info("Starting Omni GC ...")
        self.gc_measurements_db()
        self.logger.info("Ended Omni GC")

    def import_orders(self):
        # logs the start and the end of the import as debug, as it runs in
        # a short cycle of its own (eg: every 15 minutes) mostly with no order
        # to import, the imported orders being logged as info
        self.logger.debug("Starting Omni import ...")
        self.import_orders_db()
        self.logger.debug("Ended Omni import")

    def sync_products_store(self):
        self.logger.info("Starting syncing of products from store ...")

        api = self.get_api()
        offset = 0
        failures = 0

        while True:
            kwargs = {
                "filter_string": "",
                "start_record": offset,
                "number_records": self.records,
                "filters[]": ["sellable:equals:2"],
            }
            timestamp = time.time()
            merchandise = api.list_store_merchandise(store_id=self.store, **kwargs)
            if not merchandise:
                break
            offset += len(merchandise)

            for merchandise in merchandise:
                _class = merchandise["_class"]
                is_product = _class in ("Product",)
                is_sub_product = _class in ("SubProduct",)
                is_valid = is_product or is_sub_product
                if not is_valid:
                    continue
                object_id = merchandise["object_id"]
                try:
                    inventory_line, inventory_lines = self.get_inventory_lines(
                        object_id
                    )
                except Exception as exception:
                    failures += 1
                    if failures >= FAILURES:
                        raise
                    self.logger.warn(
                        "Problem retrieving merchandise %d - %s ..."
                        % (object_id, exception)
                    )
                    continue
                failures = 0
                if is_product:
                    self.sync_product_safe(
                        merchandise,
                        timestamp=timestamp,
                        inventory_line=inventory_line,
                        inventory_lines=inventory_lines,
                    )
                else:
                    self.sync_sub_product_safe(
                        merchandise,
                        timestamp=timestamp,
                        inventory_line=inventory_line,
                        inventory_lines=inventory_lines,
                    )

        self.logger.info("Ended syncing of products from store")

    def sync_products_db(self):
        self.logger.info("Starting syncing of products in database ...")

        api = self.get_api()
        products = budy.Product.find()

        self.logger.info("Syncing %d products in database ..." % len(products))

        failures = 0

        for product in products:
            object_id = product.meta.get("object_id", None)
            if not object_id:
                continue
            timestamp = time.time()
            try:
                merchandise = api.get_product(object_id)
            except self.get_exception():
                continue
            except Exception as exception:
                failures += 1
                if failures >= FAILURES:
                    raise
                self.logger.warn(
                    "Problem retrieving product %d - %s ..." % (object_id, exception)
                )
                continue
            failures = 0
            if not merchandise:
                continue

            # skips the product in case its code changed in Omni, as another one
            # would be created with no stock and prices, being left to the listing
            # of the store, that has them
            if not merchandise["company_product_code"] == product.product_id:
                continue

            merchandise.pop("stock_on_hand", None)
            merchandise.pop("retail_price", None)
            merchandise.pop("price", None)
            self.sync_product_safe(merchandise, timestamp=timestamp)

        self.logger.info("Ended syncing of products in database")

    def sync_measurements_db(self):
        self.logger.info("Starting syncing of measurements in database ...")

        api = self.get_api()
        measurements = budy.Measurement.find()

        self.logger.info("Syncing %d measurements in database ..." % len(measurements))

        failures = 0

        for measurement in measurements:
            object_id = measurement.meta.get("object_id", None)
            if not object_id:
                continue
            timestamp = time.time()
            try:
                merchandise = api.get_sub_product(object_id)
            except self.get_exception():
                continue
            except Exception as exception:
                failures += 1
                if failures >= FAILURES:
                    raise
                self.logger.warn(
                    "Problem retrieving sub product %d - %s ..."
                    % (object_id, exception)
                )
                continue
            failures = 0
            if not merchandise:
                continue

            # skips the measurement in case its code or product changed in Omni,
            # for the same reason, the current one being kept until the new one
            # is created from the listing of the store
            if self.is_changed(measurement, merchandise, merchandise):
                continue

            merchandise.pop("stock_on_hand", None)
            merchandise.pop("retail_price", None)
            merchandise.pop("price", None)
            self.sync_sub_product_safe(merchandise, timestamp=timestamp)

        self.logger.info("Ended syncing of measurements in database")

    def fix_products_db(self):
        products = budy.Product.find()

        self.logger.info("Fixing %d products in database ..." % len(products))

        for product in products:
            # locks the product and reloads it right before its fix, as it may
            # have changed since the start of the run (eg: synced by hand), so
            # that it's not overwritten with its previous values, skipping it
            # in case it's being synced by hand (that also fixes it)
            if not self.lock_safe(product):
                continue
            try:
                _product = product.reload(raise_e=False)
                if _product:
                    _product.fix_s()
            finally:
                product._unlock_omni()

    def fix_measurements_db(self):
        measurements = budy.Measurement.find()

        self.logger.info("Fixing %d measurements in database ..." % len(measurements))

        for measurement in measurements:
            # locks the product of the measurement, as the sync by hand of a
            # product also changes its measurements, and reloads it right before
            # its fix, as it may have changed since the start of the run
            product = measurement.product and measurement.product.resolve()
            if not self.lock_safe(product):
                continue
            try:
                _measurement = measurement.reload(raise_e=False)
                if _measurement:
                    _measurement.fix_s()
            finally:
                if product:
                    product._unlock_omni()

    def gc_measurements_db(self):
        measurements = budy.Measurement.find()

        self.logger.info(
            "Running GC for %d measurements in database ..." % len(measurements)
        )

        # sorts the measurements (product dimensions) according to the
        # modified data, from latest to oldest to be able to iterate
        # over them to remove possible duplication from the database
        measurements.sort(key=lambda v: v.meta.get("modify_date", 0), reverse=True)

        # creates the list that is going to be used to detect possible
        # duplicated sub product object ids
        object_ids = []

        # iterates over the complete set of measurements, trying to
        # discover any possible duplicated measurement in case it exists
        # removes it immediately from the data source, to avoid any
        # possible duplicated value (would create issue in product)
        for measurement in measurements:
            # skips the measurements that are unknown to Omni (eg: created by
            # hand), as they are not duplicates of each other
            object_id = measurement.meta.get("object_id", None)
            if not object_id:
                continue
            if object_id in object_ids:
                # locks the product of the measurement, as it's also saved by the
                # removal, keeping the measurement until the next run in case the
                # product is being synced by hand
                product = measurement.product and measurement.product.resolve()
                if not self.lock_safe(product):
                    continue
                try:
                    _measurement = measurement.reload(raise_e=False)
                    if _measurement:
                        _measurement.delete()
                finally:
                    if product:
                        product._unlock_omni()
            else:
                object_ids.append(object_id)

    def import_orders_db(self):
        # retrieves the (paid) orders waiting to be imported into Omni that
        # are due, skipping the ones whose failed import is not to be retried
        # yet (so that their attempts are spaced by an import cycle, even when
        # the payments of other orders wake the import), returning immediately
        # in case there's none, avoiding any request
        now = time.time()
        orders = budy.Order.find_e(omni_pending=True)
        orders = [order for order in orders if (order.omni_retry or 0.0) <= now]
        if not orders:
            return

        # retrieves the invoice threshold of Omni once for every order,
        # skipping the import in case it can't be retrieved, so that it's
        # tried again in the next run, with no failed attempt counted for
        # the orders, as their documents depend on it, the failures that
        # won't go away by themselves (eg: missing permissions) being
        # logged as errors and the other ones (eg: Omni is down) as warnings
        try:
            threshold = self.get_threshold()
        except Exception as exception:
            if self.is_permanent(exception):
                self.logger.error(
                    "Problem retrieving the invoice threshold - %s ..." % exception
                )
            else:
                self.logger.warn(
                    "Problem retrieving the invoice threshold - %s ..." % exception
                )
            return

        self.logger.info("Importing %d orders into Omni ..." % len(orders))

        for order in orders:
            self.import_order_safe(order, threshold=threshold)

    def sync_product_single(self, product, measurements=True):
        """
        Syncs a single product from Omni, with the same data as the sync
        of the complete catalogue, raising any problem found instead of
        only logging it, as it's meant to be run by hand.

        The product is locked while its sync runs, so that neither another
        sync of it nor the one of the catalogue changes it, and the data
        (images included) is retrieved from Omni before any change, so that
        the product remains as it is in case its retrieval fails.

        :type product: Product
        :param product: The product to be synced, that must have been
        previously imported from Omni.
        :type measurements: bool
        :param measurements: If the measurements (sizes) of the product
        should also be synced.
        """

        api = self.get_api()

        object_id = product.meta.get("object_id", None) if product.meta else None
        appier.verify(object_id, message="Product not imported from Omni", code=400)

        product._lock_omni()
        try:
            # verifies that the product is still the one with the same code
            # in Omni, as another product would be created/updated otherwise
            item = self.get_store_merchandise(api.get_product(object_id))
            appier.verify(
                item[0]["company_product_code"] == product.product_id,
                message="Product code changed in Omni",
                code=409,
            )
            images = self.sync_images(object_id)

            sub_items = []
            for measurement in product.measurements if measurements else []:
                # skips the measurements that no longer exist and the ones
                # that are unknown to Omni (eg: created by hand)
                meta = getattr(measurement, "meta", None) or dict()
                object_id = meta.get("object_id", None)
                if not object_id:
                    continue

                # verifies that the measurement is still the same one of the
                # same product, for the same reason, leaving a changed one to
                # the sync of the catalogue (that removes the previous one)
                sub_product = api.get_sub_product(object_id)
                sub_item = self.get_store_merchandise(sub_product)
                appier.verify(
                    not self.is_changed(measurement, sub_product, sub_item[0]),
                    message="Size code or product changed in Omni",
                    code=409,
                )
                sub_items.append((sub_product, sub_item))

            try:
                # syncs the product before its measurements, as they use some
                # of its values (eg: the discount)
                merchandise, inventory_line, inventory_lines = item
                self.sync_product(
                    merchandise,
                    inventory_line=inventory_line,
                    inventory_lines=inventory_lines,
                    images=images,
                )
                for sub_product, sub_item in sub_items:
                    merchandise, inventory_line, inventory_lines = sub_item
                    self.sync_sub_product(
                        merchandise,
                        inventory_line=inventory_line,
                        inventory_lines=inventory_lines,
                        sub_product=sub_product,
                    )
            finally:
                # fixes the product, so that its stock and prices are the ones
                # of its measurements, and sets the time of the sync (its end, as
                # the data was retrieved until then), also in case of a failure,
                # as part of the data may have already been changed
                if sub_items:
                    product.reload().fix_s()
                fields = dict(omni_sync=time.time())
                if measurements:
                    fields.update(omni_sync_measurements=fields["omni_sync"])
                product._set_fields(**fields)
        finally:
            product._unlock_omni()

    def sync_product_safe(self, merchandise, timestamp=None, *args, **kwargs):
        product = None
        try:
            product = self.lock_product(
                merchandise["company_product_code"], timestamp=timestamp
            )
            self.sync_product(merchandise, *args, **kwargs)
        except Exception as exception:
            object_id = merchandise["object_id"]

            # skips the product in case it's locked by another sync of it or
            # it was synced by hand after the retrieval of the merchandise, to
            # be synced again in the next run
            if self.is_locked(exception):
                self.logger.info(
                    "Skipping product %d - %s ..." % (object_id, exception)
                )
                return

            self.logger.warn(
                "Problem syncing product %d - %s ..." % (object_id, exception)
            )
            lines = traceback.format_exc().splitlines()
            for line in lines:
                self.logger.info(line)
        finally:
            if product:
                product._unlock_omni()

    def sync_product(
        self,
        merchandise,
        inventory_line=None,
        inventory_lines=None,
        force=False,
        images=None,
    ):
        # retrieves some of the most general attributes of the
        # merchandise that is going to be integrated as a product
        _class = merchandise["_class"]
        object_id = merchandise["object_id"]

        # builds a new product instance from the merchandise
        # information that has just been retrieved
        product = budy.Product.from_omni(
            merchandise,
            inventory_line=inventory_line,
            inventory_lines=inventory_lines,
            force=force,
        )
        product.save()

        # syncs the images of the product (in case they were not provided),
        # set in it only once all of them are ready, so that a failure in one
        # of them never leaves the product with only some of its images
        if images == None:
            images = self.sync_images(object_id)
        if images:
            # reloads the product, as it may have changed while its images
            # were being retrieved (eg: its stock, by the payment of an order)
            product = product.reload()
            product.images = images
            product.save()

    def sync_images(self, object_id):
        # retrieves the reference to the API object that is
        # going to be used for API based operations
        api = self.get_api()

        # creates the list that is going to store the images
        # of the merchandise, both the original and resized ones
        images = []

        # retrieves the media information associated with the
        # current merchandise to be able to sync it by either
        # creating new local medias or re-using existing ones
        media = api.info_media_entity(object_id, dimensions="original")

        # iterates over the complete set of media associated with
        # the current product to try to create/update its media
        for item in media:
            # creates the unique value for the media from its object
            # identifier and its last modification data, using this
            # value tries to retrieve a possible already existing
            # and equivalent media (avoids duplication)
            unique = "%d-%d" % (item["object_id"], item["modify_date"])
            _media = budy.Media.get(unique=unique, raise_e=False)

            # in case the media does not exist, tries to retrieve the
            # new remote data from the source and create a new media
            if not _media:
                media_url = api.get_media_url(item["secret"])
                data = appier.get(media_url)
                _media = budy.Media(
                    description=item["dimensions"],
                    label=item["label"],
                    order=item["position"] or 1,
                    size=item["dimensions"],
                    unique=unique,
                    file=appier.File((item["label"], None, data)),
                )
                _media.save()

            # iterates over the complete set of resized images to
            # be created and for each of them verifies it has to
            # be generated or if one already exists
            for suffix, size in (
                ("thumbnail", 260),
                ("thumbnail_2x", 540),
                ("large", 540),
                ("large_2x", 1080),
            ):
                resized_unique = "%s-%s" % (unique, suffix)
                resized = budy.Media.get(unique=resized_unique, raise_e=False)
                if not resized:
                    resized = _media.thumbnail_s(width=size, suffix=suffix)
                    resized.save()
                images.append(resized)

            images.append(_media)

        return images

    def sync_sub_product_safe(self, merchandise, timestamp=None, *args, **kwargs):
        product = None
        try:
            # locks the (parent) product of the sub product, as the sync of
            # a product by hand may also sync its sub products
            sub_product = self.get_api().get_sub_product(merchandise["object_id"])
            product = self.lock_product(
                sub_product["product"]["company_product_code"],
                timestamp=timestamp,
                field="omni_sync_measurements",
            )
            self.sync_sub_product(merchandise, sub_product=sub_product, *args, **kwargs)
        except Exception as exception:
            object_id = merchandise["object_id"]

            # skips the sub product in case its product is locked by another
            # sync of it or they were synced by hand after the retrieval of
            # the merchandise, to be synced again in the next run
            if self.is_locked(exception):
                self.logger.info(
                    "Skipping sub product %d - %s ..." % (object_id, exception)
                )
                return

            self.logger.warn(
                "Problem syncing sub product %d - %s ..." % (object_id, exception)
            )
            lines = traceback.format_exc().splitlines()
            for line in lines:
                self.logger.info(line)
        finally:
            if product:
                product._unlock_omni()

    def sync_sub_product(
        self,
        merchandise,
        inventory_line=None,
        inventory_lines=None,
        force=False,
        sub_product=None,
    ):
        api = self.get_api()

        object_id = merchandise["object_id"]
        sub_product = sub_product or api.get_sub_product(object_id)

        product = sub_product["product"]

        # tries to run the conversion process from the sub product and
        # associated merchandise value to the measurement in case it fails
        # (meaning that no product was found) a new try will be made after
        # the proper associated (parent) product is created
        measurement = budy.Measurement.from_omni(
            merchandise,
            sub_product=sub_product,
            inventory_line=inventory_line,
            inventory_lines=inventory_lines,
            force=force,
        )
        if not measurement:
            product = api.get_product(product["object_id"])
            product, product_line, product_lines = self.get_store_merchandise(product)
            self.sync_product(
                product,
                inventory_line=product_line,
                inventory_lines=product_lines,
                force=True,
            )
            measurement = budy.Measurement.from_omni(
                merchandise,
                sub_product=sub_product,
                inventory_line=inventory_line,
                inventory_lines=inventory_lines,
                force=force,
            )

        if not measurement:
            return

        measurement.save()

        parent = measurement.product

        if not measurement in parent.measurements:
            parent.measurements.append(measurement)
            parent.save()

    def import_order_safe(self, order, threshold=None):
        # reloads the order right before its import, as it may have changed
        # since the start of the run (eg: canceled or no longer paid), so
        # that it's skipped in case it's no longer waiting to be imported
        order = order.reload()
        if not order.omni_pending or not order.paid:
            return

        try:
            order.import_omni_s(invoice=True, threshold=threshold, read_threshold=False)
        except Exception as exception:
            # skips the order with no failed attempt counted in case another
            # import of it is running (eg: by hand), to be tried again (in
            # case it's still waiting to be imported) in the next run
            if getattr(exception, "code", None) == 409:
                self.logger.info(
                    "Skipping order %s, already being imported ..." % order.reference
                )
                return

            # counts the failed attempt of the order (that remains paid),
            # giving up on its automatic import once the maximum number of
            # attempts is reached (eg: a product not imported from Omni),
            # so that it's imported by hand instead of failing forever
            given_up = order.fail_omni_s(self.attempts, delay=self.retry_delay)
            if given_up:
                self.logger.error(
                    "Problem importing order %s, giving up after %d attempts - %s ..."
                    % (order.reference, order.omni_attempts, exception)
                )
            else:
                self.logger.warn(
                    "Problem importing order %s - %s ..." % (order.reference, exception)
                )
            lines = traceback.format_exc().splitlines()
            for line in lines:
                self.logger.info(line)
            return
        self.logger.info("Imported order %s into Omni ..." % order.reference)

    def get_api(self):
        import omni

        if self.api:
            return self.api
        self.api = omni.API()
        return self.api

    def get_exception(self):
        import omni

        return omni.OmniError

    def get_store_merchandise(self, entity):
        """
        Retrieves the merchandise of the provided product or sub product
        as listed by the store of the bot, with its stock and prices, and
        the inventory lines associated with it.

        In case the store doesn't list it (or there's no store set) the
        provided entity is used with no stock and (base) prices, so that the
        ones already stored are kept, instead of being set to zero.

        :type entity: Dictionary
        :param entity: The product or sub product, as returned by Omni.
        :rtype: Tuple
        :return: The merchandise, its inventory line in the store and the
        ones of the other stores (both unset if the store doesn't list it).
        """

        api = self.get_api()
        object_id = entity["object_id"]

        if self.store:
            merchandise = api.list_store_merchandise(
                store_id=self.store,
                **{"filters[]": ["object_id:equals:%d" % object_id]}
            )
            if merchandise:
                inventory_line, inventory_lines = self.get_inventory_lines(object_id)
                return merchandise[0], inventory_line, inventory_lines

        merchandise = dict(entity)
        merchandise.pop("stock_on_hand", None)
        merchandise.pop("retail_price", None)
        merchandise.pop("price", None)
        return merchandise, None, None

    def get_inventory_lines(self, object_id):
        # retrieves the inventory line of the merchandise in the store of
        # the bot and then the ones of the merchandise in the other stores
        api = self.get_api()
        inventory_lines = api.list_inventory_lines(
            store_id=self.store,
            number_records=1,
            **{
                "filter_string": "",
                "filters[]": [
                    "functional_unit:equals:%d" % self.store,
                    "merchandise:equals:%d" % object_id,
                ],
            }
        )
        inventory_line = inventory_lines[0]
        inventory_lines = api.list_inventory_lines(
            store_id=self.store,
            number_records=-1,
            **{
                "filter_string": "",
                "filters[]": [
                    "functional_unit:not_equals:%d" % self.store,
                    "merchandise:equals:%d" % object_id,
                ],
            }
        )
        return inventory_line, inventory_lines

    def lock_product(self, product_id, timestamp=None, field="omni_sync"):
        """
        Locks a product for its sync as part of the one of the complete
        catalogue, refusing it (with a 409 error) while the product is
        synced by hand, or in case it was synced by hand after the provided
        time, as the data to be synced is then older than the current one.

        :type product_id: String
        :param product_id: The identifier (code) of the product to lock.
        :type timestamp: float
        :param timestamp: The time at which the data to be synced started
        to be retrieved from Omni.
        :type field: String
        :param field: The name of the field of the product with the time of
        its last sync by hand, that is not the same for its measurements.
        :rtype: Product
        :return: The locked product, to be unlocked at the end of the sync,
        or an invalid value in case there's no such product yet.
        """

        product = budy.Product.get(product_id=product_id, raise_e=False)
        if not product:
            return None
        product._lock_omni()

        # verifies the time of the last sync by hand only once the product is
        # locked, as one may have ended right before it, releasing the lock in
        # case the product is refused
        try:
            _product = product.reload(rules=False)
            omni_sync = getattr(_product, field, None) or 0.0
            if timestamp and omni_sync >= timestamp:
                raise appier.OperationalError(
                    message="Product synced by hand in the meantime", code=409
                )
        except Exception:
            product._unlock_omni()
            raise
        return product

    def lock_safe(self, product):
        # tries to lock the product, returning if that was possible, a product
        # that doesn't exist having nothing to be locked
        if not product:
            return True
        try:
            product._lock_omni()
        except appier.OperationalError:
            return False
        return True

    def get_threshold(self):
        api = self.get_api()
        return budy.Order.get_omni_threshold(api)

    def is_changed(self, measurement, sub_product, merchandise):
        # verifies if the code or the product of the measurement are no longer
        # the ones that it has in Omni, a new measurement being created if it's
        # synced, as both of them are used to find the one to be updated
        product = measurement.product and measurement.product.resolve()
        product_id = product.product_id if product else None
        code = measurement.meta.get("company_product_code", None)
        if not sub_product["product"]["company_product_code"] == product_id:
            return True
        return not merchandise["company_product_code"] == code

    def is_locked(self, exception):
        # verifies if the provided exception is the refusal of the lock of a
        # product, and not any other conflict (eg: the one of an HTTP request)
        if not isinstance(exception, appier.OperationalError):
            return False
        return exception.code == 409

    def is_permanent(self, exception):
        # verifies if the provided exception is one of the failures that
        # won't go away by themselves, as the ones of the code (eg: an omni-api
        # with no configuration API or a malformed value) and the ones of the
        # HTTP request (eg: missing permissions), that wrap the HTTP error
        if isinstance(exception, (AttributeError, KeyError, TypeError, ValueError)):
            return True
        error = getattr(exception, "error", exception)
        code = getattr(error, "code", None)
        return code in (401, 403, 404)
