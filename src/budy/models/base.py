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

import appier
import appier_extras


class BudyBase(appier_extras.admin.Base):
    slug = appier.field(index="hashed", safe=True)

    slug_id = appier.field(index="hashed", safe=True, description="Slug ID")

    tokens = appier.field(index="hashed", safe=True)

    @classmethod
    def is_abstract(cls):
        return True

    @classmethod
    def token_names(cls):
        return []

    @classmethod
    def find_s(cls, *args, **kwargs):
        find_s = kwargs.get("find_s", None)
        if find_s:
            kwargs["find_s"] = cls._simplify(find_s)
        return cls.find(*args, **kwargs)

    @classmethod
    def find_se(cls, *args, **kwargs):
        find_s = kwargs.get("find_s", None)
        if find_s:
            kwargs["find_s"] = cls._simplify(find_s)
        return cls.find_e(*args, **kwargs)

    @classmethod
    def _simplify(cls, value):
        return appier.App._simplify(value)

    @classmethod
    def _pluralize(cls, value):
        return value + "s"

    @classmethod
    def _is_mongo(cls):
        # verifies if the data source in use is MongoDB, the only engine for
        # which the atomic operations (eg: the lock of the Omni imports of the
        # orders and the targeted writes) are implemented, the other engines
        # (eg: TinyDB) using basic implementations through the model API
        adapter = appier.get_adapter()
        return isinstance(adapter, appier.MongoAdapter)

    def pre_save(self):
        appier_extras.admin.Base.pre_save(self)
        self._update_slug()
        self._update_tokens()

    def post_save(self):
        appier_extras.admin.Base.post_save(self)
        self._update_slug_s()

    @appier.operation(name="Update Slug")
    def update_slug_s(self):
        self._update_slug()
        self.save()

    @appier.operation(name="Update Tokens")
    def update_tokens_s(self):
        self._update_tokens()
        self.save()

    def _update_slug_s(self):
        slug = self.slug if hasattr(self, "slug") else None
        slug_id = self.slug_id if hasattr(self, "slug_id") else None
        self._update_slug()
        has_changed = not slug == self.slug or not slug_id == self.slug_id
        if not has_changed:
            return
        self.save()

    def _update_slug(self):
        cls = self.__class__
        title_name = cls.title_name()
        title_value = self[title_name]
        self.slug = self.owner.slugify(title_value) if title_value else title_value
        if hasattr(self, "id") and not self.id == None:
            self.slug_id = self.slug + "-" + str(self.id) if self.slug else str(self.id)
        else:
            self.slug_id = None

    def _update_tokens(self):
        cls = self.__class__
        tokens = []
        for name, pluralize in cls.token_names():
            field_tokens = self._get_tokens(name, pluralize=pluralize)
            tokens.extend(field_tokens)
        tokens = list(set(tokens))
        tokens.sort()
        self.tokens = "|".join(tokens)

    def _get_tokens(self, name, pluralize=False):
        cls = self.__class__

        tokens = []

        names = name.split(".")
        name = names[0]
        names = names[1:] if len(names) > 1 else []
        if not hasattr(self, name):
            return []

        value = getattr(self, name)
        if not value:
            return []

        is_iterable = hasattr(value, "__iter__")
        is_iterable = is_iterable and not appier.legacy.is_string(value, all=True)
        values = value if is_iterable else [value]

        for value in values:
            for _name in names:
                if not value:
                    break
                value = getattr(value, _name)
            if not value:
                continue
            token = value
            token = cls._simplify(token)
            token_p = cls._pluralize(token)
            tokens.append(token)
            if pluralize:
                tokens.append(token_p)

        return tokens

    def _set_fields(self, **values):
        # sets the provided values in the data source entry of the entity (and
        # in the instance), with MongoDB through a targeted update, so that no
        # other value of the entity changed in the meantime (eg: by an admin)
        # is overwritten, and with any other engine (eg: TinyDB) through the
        # save of a reloaded entity, that may overwrite a change made between
        # its reload and its save
        if self.__class__._is_mongo():
            store = self._get_store()
            store.update({"_id": self._id}, {"$set": values})
        else:
            entity = self.reload()
            for name, value in appier.legacy.iteritems(values):
                setattr(entity, name, value)
            entity.save()
        for name, value in appier.legacy.iteritems(values):
            setattr(self, name, value)

    def _push_fields(self, **values):
        # appends the provided values to the lists of the data source entry of
        # the entity (and of the instance), with MongoDB through an atomic update,
        # so that the values appended in the meantime (eg: by the bot) are kept,
        # and with any other engine (eg: TinyDB) through the save of a reloaded
        # entity, that may overwrite a change made between its reload and its save
        if self.__class__._is_mongo():
            store = self._get_store()
            pushes = dict((name, {"$each": value}) for name, value in values.items())
            store.update({"_id": self._id}, {"$push": pushes})
        else:
            entity = self.reload()
            for name, value in appier.legacy.iteritems(values):
                setattr(entity, name, (getattr(entity, name) or []) + value)
            entity.save()
        for name, value in appier.legacy.iteritems(values):
            setattr(self, name, (getattr(self, name) or []) + value)

    def _lock_field(self, name, timeout, message=None):
        """
        Locks the entity through the provided (time) field, refusing the
        lock while another holder has it, unless that lock is stale (older
        than the timeout, eg: as the process that held it was killed).

        With MongoDB the lock is taken atomically, setting the new lock only
        in case the current one is still the one read, so that from concurrent
        requests a single one of them gets the lock. With any other engine
        (eg: TinyDB) no lock is taken, as it has no such atomic operation.

        :type name: String
        :param name: The name of the field that holds the time at which the
        entity was locked (zero while it's not locked).
        :type timeout: float
        :param timeout: The time (in seconds) after which the lock is
        considered stale and may be taken by another holder.
        :type message: String
        :param message: The message of the error raised in case the lock
        is refused.
        """

        # takes no lock with an engine other than MongoDB, as the lock
        # depends on its atomic find and modify operation
        if not self.__class__._is_mongo():
            return

        # retrieves the current lock of the entity from the data source (as
        # the instance may be stale), refusing a lock that is still valid
        current = time.time()
        store = self._get_store()
        model = store.find_one({"_id": self._id})
        lock = model.get(name, None) if model else None
        if lock and current - lock < timeout:
            raise appier.OperationalError(message=message, code=409)

        # sets the new lock only in case the current one is still the one
        # read, the lock being refused in case another holder took it first
        model = store.find_and_modify(
            {"_id": self._id, name: lock}, {"$set": {name: current}}
        )
        if not model:
            raise appier.OperationalError(message=message, code=409)
        setattr(self, name, current)

    def _unlock_field(self, name):
        # releases the lock of the entity (with MongoDB, the only engine that
        # takes it), only in case it's still the one set by this instance, as
        # it may have been taken by another holder in the meantime (as stale)
        if not self.__class__._is_mongo():
            return
        store = self._get_store()
        store.find_and_modify(
            {"_id": self._id, name: getattr(self, name)}, {"$set": {name: 0.0}}
        )
        setattr(self, name, 0.0)
