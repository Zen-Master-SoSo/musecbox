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
import logging
from pathlib import Path
from shutil import move
from typing import ClassVar

# PyQt5 imports
from PyQt5 import uic
from PyQt5.QtCore import QDir, Qt, QTimer, pyqtSlot
from PyQt5.QtGui import QIcon
from PyQt5.QtWidgets import QApplication, QDialog, QFileDialog
from qt_extras import DevilBox, ShutUpQT
from simple_carla import EngineInitFailure, Plugin
from simple_carla.qt import QtPlugin

from musecbox import LOG_FORMAT, RENDER_FILE_TYPE, carla, set_application_style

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
		self.icon_record = QIcon.fromTheme("media-record")
		self.icon_stop = QIcon.fromTheme("media-playback-stop")
		self.finished.connect(self.cleanup)
		self.auto_start = False
		self.auto_stop = False
		self.recording_started = False
		self.chk_auto_start.stateChanged.connect(self.slot_autostart_state_changed)
		self.chk_auto_stop.stateChanged.connect(self.slot_autostop_state_changed)
		self.b_start.toggled.connect(self.slot_start_toggled)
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
		self.slot_timer_timeout()
		self.timer.start()

	@pyqtSlot(int)
	def slot_autostart_state_changed(self, state):
		self.auto_start = bool(state)

	@pyqtSlot(int)
	def slot_autostop_state_changed(self, state):
		self.auto_stop = bool(state)

	@pyqtSlot(bool)
	def slot_start_toggled(self, state):
		if state:
			self.chk_auto_start.setChecked(False)
			self.auto_start = False
			self.lbl_recorder_state.setText('Starting')
			self.recorder.record()
			self.b_start.setIcon(self.icon_stop)
		else:
			self.chk_auto_stop.setChecked(False)
			self.auto_stop = False
			self.lbl_recorder_state.setText('Stopping')
			self.recorder.stop()
			self.b_start.setIcon(self.icon_record)

	@pyqtSlot()
	def slot_timer_timeout(self):
		info = carla().get_transport_info()
		playing = info['playing']
		recording = self.recorder.is_recording()
		if recording and not self.recording_started:	# noqa: SIM102
			if path := self.recorder.temp_path:
				self.recording_started = True
				self.lbl_tempfile.setText(path.name)
				self.lbl_tempfile.setEnabled(True)
				self.b_save.setEnabled(True)
		self.b_state.setIcon(self.icon_playing if playing else self.icon_paused)
		self.lbl_frame.setText(f'{info["frame"]:,}'.replace(',', ' '))
		self.lbl_frame.setEnabled(playing)
		if self.auto_start and playing and not recording:
			self.b_start.setChecked(True)
		elif self.auto_stop and recording and not playing:
			self.b_start.setChecked(False)
		else:
			self.lbl_recorder_state.setText('Recording' if recording else 'Ready')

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


class AudioRecorder(QtPlugin):

	plugin_def: ClassVar[dict] = {
		"name"		: 'StereoRecord',
		"build"		: 2,
		"type"		: 4,
		"filename"	: 'sc_record.lv2',
		"label"		: 'https://github.com/brummer10/screcord#stereo_record',
		"uniqueId"	: 0
	}

	def __init__(self):
		super().__init__()
		self.directory_path = Path(QDir.homePath()) / 'lv2record'
		self.directory_path.mkdir(exist_ok = True)
		self.startup_files = set(self.directory_path.iterdir())

	def ready(self):
		super().ready()
		self.parameter('FORM').value = 0.0

	def record(self):
		self.cleanup()
		self.parameter('REC').value = 1.0

	def stop(self):
		self.parameter('REC').value = 0.0

	def is_recording(self):
		return bool(self.parameter('REC').value)

	@property
	def temp_path(self):
		"""
		Returns a Path pointing to the file that the plugin is recording to.
		The file is created only when the plugin starts recording.
		"""
		new_paths = set(self.directory_path.iterdir()) - self.startup_files
		if len(new_paths) == 0:
			return None
		if len(new_paths) == 1:
			return new_paths.pop()
		raise RuntimeWarning('Multiple files saved by lv2record')

	def save_as(self, filename):
		logging.debug('AudioRecorder.save_as "%s"', filename)
		move(self.temp_path, filename)

	def got_removed(self):
		logging.debug('AudioRecorder.got_removed - cleaning up')
		self.cleanup()

	def cleanup(self):
		for path in set(self.directory_path.iterdir()) - self.startup_files:
			path.unlink()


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
