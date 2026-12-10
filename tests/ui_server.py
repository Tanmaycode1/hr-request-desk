"""Explicit scripted-model server used only by the browser integration check."""

import os

import hrdesk.app as module
from hrdesk.app import app
from hrdesk.engine import Desk
from tests.fake_model import ScriptedModel


def create_app():
    instance = Desk(os.environ["HR_UI_TEST_DB"], model=ScriptedModel())
    module.desk = lambda: instance
    return app
