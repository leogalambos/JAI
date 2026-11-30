# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Versioned views of replay indexes with no scan at reader admission."""
from collections.abc import Mapping, MutableMapping, Sequence
from threading import RLock
from weakref import WeakValueDictionary


_MISSING = object()


class _LedgerMap(MutableMapping):
    """An ordered replay index that retains changed slots for active readers."""

    def __init__(self):
        self._entries = {}
        self._order = []
        self._has_deletions = False
        self._readers = WeakValueDictionary()
        self._lock = RLock()

    def __getitem__(self, key):
        return self._entries[key][1]

    def __setitem__(self, key, value):
        with self._lock:
            previous = self._entries.get(key, _MISSING)
            if previous is _MISSING:
                position = len(self._order)
                self._order.append(key)
            else:
                position = previous[0]
                self._retain(key, previous)
            self._entries[key] = (position, value)

    def __delitem__(self, key):
        with self._lock:
            self._retain(key, self._entries[key])
            del self._entries[key]
            self._has_deletions = True

    def __iter__(self):
        return iter(self._entries)

    def __len__(self):
        return len(self._entries)

    def _retain(self, key, previous):
        # New positions lie outside older readers' captured frontier.
        for reader in self._readers.values():
            if previous[0] < reader._frontier:
                reader._retained.setdefault(key, previous)

    def _pin(self):
        with self._lock:
            reader = _PinnedMap(self)
            self._readers[id(reader)] = reader
            return reader


class _PinnedMap(Mapping):
    """A stable view of exactly the ordered entries present at admission."""

    def __init__(self, owner):
        self._owner = owner
        self._frontier = len(owner._order)
        self._size = len(owner)
        self._ordered_prefix = not owner._has_deletions
        self._retained = {}

    def _entry(self, key):
        owner = self._owner
        with owner._lock:
            entry = self._retained.get(key, _MISSING)
            if entry is _MISSING:
                entry = owner._entries.get(key, _MISSING)
            if entry is _MISSING or entry[0] >= self._frontier:
                raise KeyError(key)
            return entry

    def __getitem__(self, key):
        return self._entry(key)[1]

    def __iter__(self):
        for position in range(self._frontier):
            key = self._owner._order[position]
            if self._ordered_prefix:
                yield key
                continue
            try:
                entry = self._entry(key)
            except KeyError:
                continue
            if entry[0] == position:
                yield key

    def __len__(self):
        return self._size


class _PinnedLog(Sequence):
    """A reader's fixed prefix of a shared append-only sequence."""

    def __init__(self, rows):
        self._rows = rows
        self._size = len(rows)

    def __len__(self):
        return self._size

    def __getitem__(self, index):
        if isinstance(index, slice):
            indices = range(*index.indices(self._size))
            return [self._rows[position] for position in indices]
        position = index if index >= 0 else self._size + index
        if not 0 <= position < self._size:
            raise IndexError(index)
        return self._rows[position]
