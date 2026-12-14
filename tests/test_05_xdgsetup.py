#  musecbox/tests/test_05_xdgsetup.py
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
from pathlib import Path

from musecbox import MusecBoxSetup

from . import *


def test_setup_instantiation():
	setup = MusecBoxSetup()
	assert isinstance(setup.application_icon['svg'], Path)
	assert setup.application_icon['svg'].exists()
	assert isinstance(setup.file_icon['svg'], Path)
	assert setup.file_icon['svg'].exists()


#  end musecbox/tests/test_05_xdgsetup.py
