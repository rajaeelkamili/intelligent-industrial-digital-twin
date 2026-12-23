import pytest
from fastapi.testclient import TestClient

from backend import main


@pytest.fixture(scope="session")
def client():
    """The whole application, called from this computer. Models are trained once."""
    with TestClient(main.app, base_url="http://localhost", client=("127.0.0.1", 50000)) as c:
        yield c


@pytest.fixture
def models(client):
    return main.plant.models


@pytest.fixture
def access():
    """Lets a test set keys, and restores the open mode afterwards."""
    before = main.access.keys
    yield main.access
    main.access.keys = before
    main.access.sessions.clear()


@pytest.fixture
def running(client):
    """A plant with enough history for every estimate, whatever ran before."""
    main.plant.reset()
    for _ in range(40):
        main.plant.tick()
