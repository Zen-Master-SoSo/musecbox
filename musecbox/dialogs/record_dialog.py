#  musecbox/dialogs/record_dialog.py
#
#  Copyright 2025 Leon Dionne <ldionne@dridesign.sh.cn>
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
#  pylint: disable = duplicate-code
#
"""
Provides a dialog which shows modal when recording.
"""
import logging	 # pylint: disable = unused-import
from pathlib import Path
from time import sleep
from qt_extras import DevilBox, ShutUpQT
from simple_carla import Plugin, EngineInitFailure

# PyQt5 imports
from PyQt5 import uic
from PyQt5.QtCore import Qt, pyqtSlot, QTimer, QDir
from PyQt5.QtWidgets import QApplication, QDialog

from musecbox import set_application_style, carla, main_window, LOG_FORMAT
from musecbox.audio_recorder import AudioRecorder


CONNECT_DELAY	= 300
START_DELAY		= 500
STOP_DELAY		= 1500
TIMER_MS		= 200


class RecordDialog(QDialog):

	def __init__(self, parent, path):
		super().__init__(parent)
		with ShutUpQT():
			uic.loadUi(Path(__file__).parent.joinpath('record_dialog.ui'), self)
		path = Path(path).with_suffix('.wav')
		self.lbl_filename.setText(str(path))
		self.accepted.connect(self.accept_event)
		self.finished.connect(self.cleanup)
		self.timer = QTimer()
		self.timer.setInterval(TIMER_MS)
		self.timer.timeout.connect(self.slot_timer_timeout)
		self.setAttribute(Qt.WA_DeleteOnClose)
		self.recorder = AudioRecorder()
		self.recorder.sig_ready.connect(self.slot_recorder_ready, type = Qt.QueuedConnection)
		self.waiting_to_start = True
		try:
			carla().transport_pause()
			self.recorder.add_to_carla()
		except Exception as e:
			DevilBox(e)
			QTimer.singleShot(0, self.close)	# Event loop hasn't started yet.

	def cleanup(self):
		logging.debug('RecordDialog.cleanup: removing "%s"', self.recorder)
		self.recorder.remove_from_carla()
		del self.recorder

	@pyqtSlot(Plugin)
	def slot_recorder_ready(self, _):
		logging.debug('RecordDialog.slot_recorder_ready')
		for client in set(source_client \
			for patchbay_client in carla().system_audio_in_clients() \
			for source_client in patchbay_client.audio_input_clients()):
			client.connect_audio_outputs_to(self.recorder)
		QTimer.singleShot(CONNECT_DELAY, self.slot_connections_ready)

	@pyqtSlot()
	def slot_connections_ready(self):
		logging.debug('RecordDialog.slot_connections_ready')
		self.timer.start()

	@pyqtSlot()
	def slot_timer_timeout(self):
		info = carla().get_transport_info()
		self.lbl_frame.setText(str(info['frame']))
		if self.waiting_to_start and info['playing']:
			self.recorder.record()
			self.waiting_to_start = False
		elif not self.waiting_to_start and not info['playing']:
			self.timer.stop()
			self.lbl_frame.setText('-----')
			self.accept()

	@pyqtSlot()
	def accept_event(self):
		logging.debug('RecordDialog.accept_event')
		self.recorder.save_as(self.lbl_filename.text())


# pylint: disable = duplicate-code
class TestApp(QApplication):

	def __init__(self):
		super().__init__([])
		set_application_style()
		carla().sig_engine_started.connect(self.slot_engine_started, type = Qt.QueuedConnection)
		try:
			carla().engine_init()
		except EngineInitFailure as e:
			DevilBox(f'<h2>{e.args[0]}</h2><p>Possible reason:<br/>{e.args[1]}</p>' \
				if e.args[1] else e.args[0])
			QTimer.singleShot(0, self.quit)	# Event loop hasn't started yet.

	@pyqtSlot(int, int, int, int, float, str)
	def slot_engine_started(self, *_):
		logging.debug('======= Engine started ======== ')
		dialog = RecordDialog(None, Path(QDir.homePath()) / 'musecbox-test-file')
		dialog.exec()
		carla().delete()


def main():
	logging.basicConfig(level = logging.DEBUG, format = LOG_FORMAT)
	TestApp().exec()


if __name__ == "__main__":
	main()


#  end musecbox/dialogs/record_dialog.py
