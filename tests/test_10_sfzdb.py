#  musecbox/tests/test_10_sfzdb.py
#
#  Copyright 2026 Leon Dionne <ldionne@dridesign.sh.cn>
#
#  This program is free software; you can redistribute it and/or modify
#  it under the terms of the GNU General Public License as published by
#  the Free Software Foundation; either version 2 of the License, or
#  (at your option) any later version.
#
#  This program is distributed in the hope that it will be useful,
#  but WITHOUT ANY WARRANTY; without even the implied warranty of
#  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#  GNU General Public License for more details.
#
#  You should have received a copy of the GNU General Public License
#  along with this program; if not, write to the Free Software
#  Foundation, Inc., 51 Franklin Street, Fifth Floor, Boston,
#  MA 02110-1301, USA.
#
import logging  # noqa: F401

import pytest

from musecbox.sfzdb import SFZDatabase, SFZRecord, VoiceName

from . import *


@pytest.fixture(scope = 'module')
def db(tmp_path_factory):
	return SFZDatabase(tmp_path_factory.mktemp("data") / "sfzs.db")

@pytest.fixture(scope = 'session')
def sfz_paths():
	return list(Path(__file__).parent.joinpath('sfzs').iterdir())


def test_db_instantiation(db):
	assert isinstance(db, SFZDatabase)

def test_sfz_insertion(db, sfz_paths):
	for path in sfz_paths[:2]:
		db.insert_sfz(path)
	recs = db.sfzs()
	assert len(recs) == 2
	rec = recs.pop()
	assert isinstance(rec, SFZRecord)
	assert isinstance(rec.mappings(), list)
	assert len(rec.mappings()) == 0
	db.insert_sfzs(sfz_paths[2:4])
	assert len(db.sfzs()) == 4
	db.insert_sfzs(sfz_paths[:4])
	assert len(db.sfzs()) == 4

def test_paths(db, sfz_paths):
	db.insert_sfzs(sfz_paths[:16])
	plist = db.paths(None)
	assert isinstance(plist, list)
	path = plist.pop()
	assert isinstance(path, Path)

def test_remove_sfz(db):
	plist = db.paths(None)
	before_len = len(plist)
	db.remove_sfz(plist.pop())
	assert before_len - 1 == len(db.paths(None))

def test_remove_sfzs(db, sfz_paths):
	db.insert_sfzs(sfz_paths[:16])
	plist = db.paths(None)
	before_len = len(plist)
	db.remove_sfzs(plist[:8])
	assert before_len - 8 == len(db.paths(None))

def test_groups(db, sfz_paths):
	db.insert_sfzs(sfz_paths[:32])
	allpaths = db.paths(None)
	assert len(allpaths) == 32
	db.assign_group('Foo', allpaths[:10])
	foopaths = db.paths('Foo')
	assert len(foopaths) == 10
	db.remove_group('Foo')
	foopaths = db.paths('Foo')
	assert len(foopaths) == 0

def test_map_instrument(db, sfz_paths):
	n = 0
	voice_name = VoiceName('French Horns', 'normal')
	for path in sfz_paths:
		if path.stem == 'French-Horns':
			n += 1
			db.map_instrument(voice_name, path)
			break
	assert n == 1
	n = 0
	recs = db.sfzs(None)
	for rec in recs:
		if rec.path == path:
			n += 1
			maps = rec.mappings()
			assert isinstance(maps, list)
			assert len(maps) == 1
			assert isinstance(maps[0], VoiceName)
	assert n == 1
	maps = db.mappings(voice_name)
	assert isinstance(maps, list)
	assert len(maps) == 1
	assert isinstance(maps[0], SFZRecord)

def test_rank_sfzs(db, sfz_paths):
	n = 0
	voice_name = VoiceName('Violas', None)
	for path in sfz_paths:
		if path.stem == 'Violas':
			n += 1
			db.map_instrument(voice_name, path)
			break
	assert n == 1
	sfzs = db.sfzs()
	n = 0
	for sfz in sfzs:
		if sfz.path == path:
			n += 1
			break
	assert n == 1
	previously_mapped = db.mappings(voice_name, None)
	assert len(previously_mapped) > 0
	assert len(previously_mapped) == 1
	mapped, unmapped = db.rank_sfzs(voice_name, sfzs)
	assert len(unmapped) > 0
	assert len(mapped) > 0
	assert len(mapped) == 1
	assert len(unmapped) == len(sfzs) - 1
	assert isinstance(mapped[0], SFZRecord)

def test_rank_dating(db, sfz_paths):
	n = 0
	order = []
	voice_name = VoiceName('Violins', None)
	for path in sfz_paths:
		if path.stem == 'Violins' or path.stem == 'Violins-arco':
			n += 1
			db.map_instrument(voice_name, path)
			order.append(path)
	assert n == 2
	sfzs = db.sfzs()
	mapped, unmapped = db.rank_sfzs(voice_name, sfzs)
	assert len(mapped) == 2
	assert len(unmapped) == len(sfzs) - 2
	for m,o in zip(mapped, reversed(order)):
		assert m.path == o

def test_all_voices(db):
	voices = db.all_voices()
	assert isinstance(voices, list)
	assert voices


#  end musecbox/tests/test_10_sfzdb.py
