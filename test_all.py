import unittest


def load_tests(_: unittest.TestLoader, __: unittest.TestSuite, ___: str) -> unittest.TestSuite:
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    for module_name in [
        "web.app.services.tasks_test",
        "web.app.services.flow_handler_test",
        "web.app.flow.flow_repo_test",
        "web.app.flow.flow_route_test",
    ]:
        suite.addTests(loader.loadTestsFromName(module_name))
    return suite
