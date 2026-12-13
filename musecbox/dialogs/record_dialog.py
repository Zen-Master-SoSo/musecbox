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
"""
Provides a dialog which shows modal when recording.
"""
import logging	 # noqa: F401
from pathlib import Path
from qt_extras import DevilBox, ShutUpQT
from simple_carla import Plugin, EngineInitFailure

# PyQt5 imports
from PyQt5 import uic
from PyQt5.QtCore import Qt, pyqtSlot, QTimer, QDir
from PyQt5.QtGui import QIcon
from PyQt5.QtWidgets import QApplication, QDialog, QFileDialog

from musecbox import set_application_style, carla, LOG_FORMAT, RENDER_FILE_TYPE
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
		self.save_path = Path(path).with_suffix('.wav')
		self.recorder = AudioRecorder()
		self.recorder.sig_ready.connect(self.slot_recorder_ready, type = Qt.QueuedConnection)
		self.icon_paused = QIcon.fromTheme("media-playback-pause")
		self.icon_playing = QIcon.fromTheme("media-playback-start")
		self.finished.connect(self.cleanup)
		self.auto_start = False
		self.auto_stop = False
		self.transport_state = None
		self.transport_frame = None
		self.chk_auto_start.stateChanged.connect(self.slot_autostart_state_changed)
		self.chk_auto_stop.stateChanged.connect(self.slot_autostop_state_changed)
		self.b_start.clicked.connect(self.slot_start_clicked)
		self.b_save.clicked.connect(self.slot_save)
		self.b_cancel.clicked.connect(self.close)
		self.timer = QTimer()
		self.timer.setInterval(TIMER_MS)
		self.timer.timeout.connect(self.slot_timer_timeout)
		try:
			self.recorder.add_to_carla()
		except Exception as e:
			DevilBox(e)
			QTimer.singleShot(0, self.close)	# Event loop hasn't started yet.

	@pyqtSlot(Plugin)
	def slot_recorder_ready(self, _):
		self.lbl_recorder_state.setText('Connecting outputs')
		for client in { source_client \
			for patchbay_client in carla().system_audio_in_clients() \
			for source_client in patchbay_client.audio_input_clients() }:
			client.connect_audio_outputs_to(self.recorder)
		QTimer.singleShot(CONNECT_DELAY, self.slot_connections_ready)

	@pyqtSlot()
	def slot_connections_ready(self):
		self.lbl_recorder_state.setText('Ready')
		self.update_ui()
		self.timer.start()

	@pyqtSlot(int)
	def slot_autostart_state_changed(self, state):
		self.auto_start = bool(state)
		self.update_ui()

	@pyqtSlot(int)
	def slot_autostop_state_changed(self, state):
		self.auto_stop = bool(state)
		self.update_ui()

	@pyqtSlot(bool)
	def slot_start_clicked(self, state):
		logging.debug('Start button is %s', state)
		if state:
			self.recorder.record()
		else:
			self.recorder.stop()
		self.update_ui()

	def update_ui(self):
		info = carla().get_transport_info()
		self.b_state.setIcon(self.icon_playing if info['playing']
			else self.icon_paused)
		self.b_start.setIcon(self.icon_paused if self.recorder.is_recording()
			else self.icon_playing)
		self.b_start.setEnabled(not self.auto_start and not info['playing'] \
			or info['playing'] and not self.auto_stop)
		self.lbl_frame.setText(f'{info["frame"]:,}'.replace(',', ' '))
		if path := self.recorder.temp_path:
			self.lbl_tempfile.setText(path.name)
		else:
			self.lbl_tempfile.setText('')
		if self.auto_start and info['playing']:
			self.recorder.record()
		elif self.auto_stop and not info['playing']:
			self.recorder.stop()

	@pyqtSlot()
	def slot_timer_timeout(self):
		self.update_ui()

	@pyqtSlot()
	def slot_save(self):
		filename, _ = QFileDialog.getSaveFileName(
			self, "Save as ...", str(self.save_path), RENDER_FILE_TYPE)
		if filename:
			self.recorder.save_as(filename)
		self.close()

	def cleanup(self):
		logging.debug('RecordDialog.cleanup: removing "%s"', self.recorder)
		self.recorder.remove_from_carla()
		del self.recorder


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
