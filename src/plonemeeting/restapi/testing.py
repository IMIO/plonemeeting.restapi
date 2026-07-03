# -*- coding: utf-8 -*-

from plone.app.testing import FunctionalTesting
from plone.testing import zope
from plonemeeting.core.testing import PMLayer

import plonemeeting.restapi


class PMRestapiLayer(PMLayer):
    """ """


# plone.restapi ZCML + GS profile come through the imio.restapi:default
# profile dependency: no need to stack PLONE_RESTAPI_DX_FUNCTIONAL_TESTING
# (its PloneSandboxLayer fixture conflicts with the PM fixture on P6 —
# closed-connection errors while reindexing DX test indexes).
PM_REST_TESTING_PROFILE = PMRestapiLayer(
    zcml_filename="testing.zcml",
    zcml_package=plonemeeting.restapi,
    additional_z2_products=(
        "imio.dashboard",
        "plonemeeting.core",
        "Products.CMFPlacefulWorkflow",
    ),
    gs_profile_id="plonemeeting.restapi:testing",
    name="PM_REST_TESTING_PROFILE",
)


PM_REST_TEST_PROFILE_FUNCTIONAL = FunctionalTesting(
    bases=(PM_REST_TESTING_PROFILE, zope.WSGI_SERVER_FIXTURE),
    name="PM_REST_TEST_PROFILE_FUNCTIONAL",
)


PM_REST_TEST_ADD_PROFILE_FUNCTIONAL = FunctionalTesting(
    bases=(PM_REST_TESTING_PROFILE, zope.WSGI_SERVER_FIXTURE),
    name="PM_REST_TEST_ADD_PROFILE_FUNCTIONAL",
)

PM_REST_TEST_ADD_ANNEXES_PROFILE_FUNCTIONAL = FunctionalTesting(
    bases=(PM_REST_TESTING_PROFILE, zope.WSGI_SERVER_FIXTURE),
    name="PM_REST_TEST_ADD_ANNEXES_PROFILE_FUNCTIONAL",
)
