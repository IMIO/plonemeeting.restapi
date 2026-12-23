# -*- coding: utf-8 -*-

from datetime import datetime
from plonemeeting.restapi.services.get import UID_REQUIRED_ERROR
from plonemeeting.restapi.services.get import UID_WRONG_TYPE_ERROR
from plonemeeting.restapi.tests.base import BaseTestCase
from plonemeeting.restapi.utils import IN_NAME_OF_CONFIG_ID_UNAUTHORIZED
from plonemeeting.restapi.utils import IN_NAME_OF_UNAUTHORIZED
from plonemeeting.restapi.utils import NOT_ACCESSIBLE_ERROR
from plonemeeting.restapi.utils import NOT_ACCESSIBLE_IN_NAME_OF_ERROR
from plonemeeting.restapi.utils import NOT_FOUND_ERROR
from plonemeeting.restapi.utils import NOT_FOUND_IN_CFG_ERROR
from Products.PloneMeeting.config import NO_TRIGGER_WF_TRANSITION_UNTIL
from Products.PloneMeeting.tests.PloneMeetingTestCase import DEFAULT_USER_PASSWORD

import transaction


class TestServiceGetUid(BaseTestCase):
    """@get endpoint, let's get element based on UID."""

    def setUp(self):
        """ """
        super(TestServiceGetUid, self).setUp()
        # especially necessary for branch 4.1.x where proposingGroup/category
        # was mixed and MeetingItem.getCategory would return the proposingGroup or the category
        self._enableField('category')
        self.changeUser("pmManager")
        self.item1 = self.create(
            "MeetingItem",
            proposingGroup=self.developers_uid,
            externalIdentifier="EX123",
            title="My title not confidential"
        )
        self.item1_uid = self.item1.UID()
        self.item2 = self.create(
            "MeetingItem",
            proposingGroup=self.vendors_uid,
            title="My title [[confidential]]")
        self.item2_uid = self.item2.UID()
        self.meeting = self.create("Meeting", date=datetime(2021, 9, 23, 10, 0))
        self.meeting_uid = self.meeting.UID()
        transaction.commit()

    def tearDown(self):
        self.api_session.close()
        transaction.abort()

    def test_restapi_get_uid_required(self):
        """The 'UID' or 'uid' parameter must be given"""
        endpoint_url = "{0}/@get".format(self.portal_url)
        response = self.api_session.get(endpoint_url)
        self.assertEqual(response.status_code, 400, response.content)
        self.assertEqual(
            response.json(), {u"message": UID_REQUIRED_ERROR, u"type": u"BadRequest"}
        )
        endpoint_url += "?UID={0}".format(self.item1_uid)
        response = self.api_session.get(endpoint_url)
        self.assertEqual(response.status_code, 200, response.content)

    def test_restapi_get_uid_not_found(self):
        """When given UID does not exist"""
        endpoint_url = "{0}/@get?UID=unknown".format(self.portal_url)
        response = self.api_session.get(endpoint_url)
        self.assertEqual(response.status_code, 404, response.content)
        self.assertEqual(
            response.json(),
            {u'error': {
                u'message': NOT_FOUND_ERROR % ('UID', 'unknown'),
                u'type': u'NotFound'}}
        )

    def test_restapi_get_uid_not_accessible(self):
        """When given UID exists but current user can not access it"""
        endpoint_url = "{0}/@get?UID={1}".format(self.portal_url, self.item2_uid)
        # pmCreator1 can not access item with proposingGroup 'vendors'
        self.api_session.auth = ("pmCreator1", DEFAULT_USER_PASSWORD)
        response = self.api_session.get(endpoint_url)
        self.assertEqual(response.status_code, 403, response.content)
        self.assertEqual(
            response.json(),
            {u"error": {
                u'message': NOT_ACCESSIBLE_ERROR % (
                    'UID', self.item2_uid, self.meetingConfig.getId(), "pmCreator1"),
                u"type": u"Forbidden"}}
        )

    def test_restapi_uid_not_required_if_external_id(self):
        """
        if 'externalIdentifier' or 'external_id' parameter is given, UID become optional
        """
        endpoint_url = "{0}/@get?external_id=EX123".format(self.portal_url)
        response = self.api_session.get(endpoint_url)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(self.item1_uid, response.json()["UID"])

        endpoint_url = "{0}/@get?externalIdentifier=EX123".format(self.portal_url)
        response = self.api_session.get(endpoint_url)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(self.item1_uid, response.json()["UID"])

    def test_restapi_get_external_id_not_found(self):
        """When given "external_id" does not exist"""
        endpoint_url = "{0}/@get?externalIdentifier=unknown".format(self.portal_url)
        response = self.api_session.get(endpoint_url)
        self.assertEqual(response.status_code, 404, response.content)
        self.assertEqual(
            response.json(),
            {u'error': {
                u'message': NOT_FOUND_ERROR % ('externalIdentifier', 'unknown'),
                u'type': u'NotFound'}}
        )

    def test_restapi_get_external_id_not_accessible(self):
        """When given "external_id" is not accessible"""
        cfg_id = self.meetingConfig.getId()
        cfg2_id = self.meetingConfig2.getId()
        endpoint_url = "{0}/@get?externalIdentifier=EX123&config_id={1}".format(self.portal_url, cfg_id)
        # pmCreator2 can not access item with proposingGroup 'developers'
        self.api_session.auth = ("pmCreator2", DEFAULT_USER_PASSWORD)
        response = self.api_session.get(endpoint_url)
        self.assertEqual(response.status_code, 403, response.content)
        self.assertEqual(
            response.json(),
            {u"error": {
                u'message': NOT_ACCESSIBLE_ERROR % (
                    'externalIdentifier', 'EX123', cfg_id, "pmCreator2"),
                u"type": u"Forbidden"}})
        # config_id is taken into account, so we have a NotFound in cfg2
        endpoint_url = endpoint_url.replace(cfg_id, cfg2_id)
        response = self.api_session.get(endpoint_url)
        self.assertEqual(response.status_code, 404, response.content)
        self.assertEqual(
            response.json(),
            {u'error': {
                u'message': NOT_FOUND_IN_CFG_ERROR % ('externalIdentifier', 'EX123', cfg2_id),
                u'type': u'NotFound'}}
        )

    def _check_get_uid_endpoint(self, obj, endpoint_name="@get", query=""):
        """ """
        obj_uid = obj.UID()
        endpoint_url = "{0}/{1}?UID={2}{3}".format(
            self.portal_url, endpoint_name, obj_uid, query
        )
        response = self.api_session.get(endpoint_url)
        json = response.json()
        if "id" in json:
            self.assertEqual(json["id"], obj.getId())
            self.assertEqual(json["UID"], obj_uid)
        self.assertEqual(json["@type"], obj.portal_type)
        # by default, no items
        self.assertFalse("items" in json)
        return json

    def test_restapi_get_uid(self):
        """When given UID is accessible, it is returned"""
        self._check_get_uid_endpoint(obj=self.item1)

    def test_restapi_get_uid_item(self):
        """There is a @item convenience endpoint that is just a shortcut to @get"""
        self._check_get_uid_endpoint(obj=self.item1, endpoint_name="@item")

    def test_restapi_get_uid_item_wrong_type(self):
        """@item endpoint is supposed to return an item, so if we receive an UID
           of another type, we raise"""
        endpoint_url = "{0}/@item?UID={1}".format(
            self.portal_url, self.portal.Members.pmManager.UID()
        )
        response = self.api_session.get(endpoint_url)
        self.assertEqual(
            response.json(), {u"message": UID_WRONG_TYPE_ERROR, u"type": u"BadRequest"}
        )

    def test_restapi_get_uid_meeting(self):
        """There is a @meeting convenience endpoint that is just a shortcut to @get"""
        json = self._check_get_uid_endpoint(
            obj=self.meeting, endpoint_name="@meeting", query="&include_base_data=true")
        # date is included in base_data
        self.assertEqual(json['date'], u'2021-09-23T10:00:00')
        # @type is included even when include_base_data is false
        # as it is necessary to check returned type, just check that is does not break
        self.assertTrue(
            self._check_get_uid_endpoint(
                obj=self.meeting,
                endpoint_name="@meeting",
                query="&include_base_data=false"))

    def test_restapi_get_uid_meeting_wrong_type(self):
        """@meeting endpoint is supposed to return a meeting, so if we receive an UID
           of another type, we raise"""
        endpoint_url = "{0}/@meeting?UID={1}".format(
            self.portal_url, self.portal.Members.pmManager.UID()
        )
        response = self.api_session.get(endpoint_url)
        self.assertEqual(
            response.json(), {u"message": UID_WRONG_TYPE_ERROR, u"type": u"BadRequest"}
        )

    def test_restapi_get_uid_fullobjects(self):
        """By default summary is returned except when "fullobject" is given"""
        endpoint_url = "{0}/@get?UID={1}".format(
            self.portal_url, self.item1_uid
        )
        response = self.api_session.get(endpoint_url)
        json = response.json()
        # summary data
        self.assertEqual(
            sorted(json.keys()),
            [u'@extra_includes', u'@id', u'@type', u'UID', u'created',
             u'description', u'enabled', u'id',
             u'modified', u'review_state', u'title'])
        # passing an extra_include will make it use the fullobjects serializer
        endpoint_url += "&extra_include=proposing_group"
        response = self.api_session.get(endpoint_url)
        json = response.json()
        self.assertEqual(
            sorted(json.keys()),
            [u'@extra_includes', u'@id', u'@type', u'UID', u'created',
             u'extra_include_proposing_group', u'id', u'modified',
             u'review_state', u'title'])
        # fullobject is possible too
        endpoint_url += "&fullobjects"
        response = self.api_session.get(endpoint_url)
        json = response.json()
        self.assertTrue("extra_include_proposing_group" in json)
        self.assertTrue("externalIdentifier" in json)
        self.assertTrue("itemReference" in json)

    def test_restapi_get_uid_in_name_of(self):
        """Check when using parameter in_name_of"""
        # config_id is no more required (was the case before)
        endpoint_url = "{0}/@get?UID={1}&in_name_of=pmCreator1".format(
            self.portal_url, self.item1_uid
        )
        response = self.api_session.get(endpoint_url)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["UID"], self.item1_uid)

        # try to get an inaccessible element
        endpoint_url = endpoint_url.replace(self.item1_uid, self.item2_uid)
        response = self.api_session.get(endpoint_url)
        self.assertEqual(response.status_code, 403, response.content)
        self.assertEqual(
            response.json(),
            {u"error": {
                u"message": NOT_ACCESSIBLE_IN_NAME_OF_ERROR % (
                    'UID', self.item2_uid, self.meetingConfig.getId(), "pmCreator1", "pmManager"),
                u"type": u"Forbidden",
            }},
        )
        # must be MeetingManager to use in_name_of
        self.api_session.auth = ("pmCreator1", DEFAULT_USER_PASSWORD)
        response = self.api_session.get(endpoint_url)
        self.assertEqual(response.status_code, 401, response.content)
        self.assertEqual(
            response.json(),
            {
                u"message": IN_NAME_OF_UNAUTHORIZED % ("pmCreator1", "pmCreator1"),
                u"type": u"Unauthorized",
            },
        )
        # when using in_name_of, the queried configs will be restricted to the
        # MeetingConfigs the power user may access
        self.api_session.auth = ("pmManager2", DEFAULT_USER_PASSWORD)
        response = self.api_session.get(endpoint_url)
        self.assertEqual(response.status_code, 403, response.content)
        self.assertEqual(
            response.json(),
            {u"error": {
                u"message": NOT_ACCESSIBLE_IN_NAME_OF_ERROR % (
                    'UID', self.item2_uid, self.meetingConfig.getId(), "pmCreator1", "pmManager2"),
                u"type": u"Forbidden",
            }},
        )
        # when using a config_id the power user is not MeetingManager for,
        # we get a clear message
        cfg_id = self.meetingConfig.getId()
        response = self.api_session.get(endpoint_url + "&config_id={0}".format(cfg_id))
        self.assertEqual(response.status_code, 401, response.content)
        self.assertEqual(
            response.json(),
            {
                u"message": IN_NAME_OF_CONFIG_ID_UNAUTHORIZED % (
                    "pmManager2", cfg_id, "pmCreator1"),
                u"type": u"Unauthorized",
            },
        )

    def test_restapi_get_uid_extra_include_pod_templates(self):
        """Test the extra_include=pod_templates."""
        # MeetingItem
        endpoint_url = "{0}/@get?UID={1}&extra_include=pod_templates".format(
            self.portal_url, self.item1_uid
        )
        response = self.api_session.get(endpoint_url)
        json = response.json()
        item_pod_template_json = json["extra_include_pod_templates"][0]
        self.assertEqual(item_pod_template_json[u'@type'], u'ConfigurablePODTemplate')
        self.assertEqual(item_pod_template_json[u'id'], u'itemTemplate')
        self.assertEqual(item_pod_template_json[u'outputs'][0][u'format'], u'odt')
        # Meeting
        endpoint_url = "{0}/@get?UID={1}&extra_include=pod_templates".format(
            self.portal_url, self.meeting_uid
        )
        response = self.api_session.get(endpoint_url)
        json = response.json()
        meeting_pod_template_json = json["extra_include_pod_templates"][0]
        self.assertEqual(meeting_pod_template_json[u'@type'], u'ConfigurablePODTemplate')
        self.assertEqual(meeting_pod_template_json[u'id'], u'agendaTemplate')
        self.assertEqual(meeting_pod_template_json[u'outputs'][0][u'format'], u'odt')

    def test_restapi_get_uid_extra_include_annexes(self):
        """Test the extra_include=annexes."""
        # configure item1 and meeting
        self._enable_annex_config(self.item1, param="publishable")
        self._enable_annex_config(self.meeting, param="publishable")
        # MetingItem
        item_annex = self.addAnnex(self.item1, publishable=True)
        # add a second annex but it will not be retrieved
        self.addAnnex(self.item1)
        # Meeting
        meeting_annex = self.addAnnex(self.meeting, publishable=True)
        # add a second annex but it will not be retrieved
        self.addAnnex(self.meeting)

        # MeetingItem, just get the publishable annexes and include file
        endpoint_url_pattern = "{0}/@get?UID={1}&extra_include=annexes" \
            "&extra_include_annexes_fullobjects" \
            "&extra_include_annexes_publishable=true" \
            "&extra_include_annexes_metadata_fields=file"
        endpoint_url = endpoint_url_pattern.format(
            self.portal_url, self.item1_uid
        )
        response = self.api_session.get(endpoint_url)
        json = response.json()
        item_annexes_json = json["extra_include_annexes"]
        self.assertEqual(len(item_annexes_json), 1)
        self.assertEqual(item_annexes_json[0][u'@type'], u'annex')
        self.assertEqual(item_annexes_json[0][u'UID'], item_annex.UID())
        self.assertEqual(item_annexes_json[0][u'file'][u'filename'], u'FILE.txt')

        # Meeting
        endpoint_url = endpoint_url_pattern.format(
            self.portal_url, self.meeting_uid
        )
        response = self.api_session.get(endpoint_url)
        json = response.json()
        meeting_annexes_json = json["extra_include_annexes"]
        self.assertEqual(len(meeting_annexes_json), 1)
        self.assertEqual(meeting_annexes_json[0][u'@type'], u'annex')
        self.assertEqual(meeting_annexes_json[0][u'UID'], meeting_annex.UID())
        self.assertEqual(meeting_annexes_json[0][u'file'][u'filename'], u'FILE.txt')

        # getting item or meeting annexes without fullobjects also includes
        # the annex file as annex file is returned in any case
        endpoint_url_pattern = "{0}/@get?UID={1}&extra_include=annexes"
        endpoint_url = endpoint_url_pattern.format(
            self.portal_url, self.item1_uid
        )
        response = self.api_session.get(endpoint_url)
        self.assertEqual(response.status_code, 200, response.content)
        json = response.json()
        item_annexes_json = json["extra_include_annexes"]
        self.assertEqual(len(item_annexes_json), 2)
        self.assertEqual(item_annexes_json[0][u'@type'], u'annex')
        self.assertEqual(item_annexes_json[0][u'UID'], item_annex.UID())
        self.assertEqual(item_annexes_json[0][u'file'][u'filename'], u'FILE.txt')

    def test_restapi_get_uid_extra_include_linked_items(self):
        """Test the extra_include=linked_items."""
        cfg = self.meetingConfig
        self._removeConfigObjectsFor(cfg)
        cfg.setItemManualSentToOtherMCStates(('itemcreated', ))
        cfg2 = self.meetingConfig2
        cfg2_id = cfg2.getId()
        # make sure items sendable to cfg2
        cfg.setMeetingConfigsToCloneTo(
            ({'meeting_config': cfg2_id,
              'trigger_workflow_transitions_until': NO_TRIGGER_WF_TRANSITION_UNTIL}, ))
        # setup, create item, delay it, send it to cfg2
        # auto linked items
        self.changeUser('pmManager')
        item = self.create('MeetingItem', decision=self.decisionText)
        item_uid = item.UID()
        meeting = self.create('Meeting')
        self.presentItem(item)
        self.decideMeeting(meeting)
        self.do(item, 'delay')
        new_item = item.get_successors()[0]
        new_item_uid = new_item.UID()
        new_item.setOtherMeetingConfigsClonableTo((cfg2_id, ))
        cfg2_item = new_item.cloneToOtherMeetingConfig(cfg2_id)
        cfg2_item_uid = cfg2_item.UID()
        # set manually linked items
        item2 = self.create('MeetingItem', decision=self.decisionText)
        item2_uid = item2.UID()
        item3 = self.create('MeetingItem', decision=self.decisionText)
        item3_uid = item3.UID()
        item.setManuallyLinkedItems((item2.UID(), item3.UID()))
        transaction.commit()

        # by default we get the auto linked items
        endpoint_url_pattern = "{0}/@get?UID={1}&extra_include=linked_items"
        endpoint_url = endpoint_url_pattern.format(self.portal_url, item_uid)
        response = self.api_session.get(endpoint_url)
        json = response.json()
        self.assertEqual(json['extra_include_linked_items_items_total'], 2)
        self.assertEqual(
            [linked_item['UID'] for linked_item in json["extra_include_linked_items"]],
            [new_item_uid, cfg2_item_uid])
        # we may filter values by providing some catalog indexes
        # for example get only the cfg2 item, we can use real index name or easy name
        filter_endpoint_url = endpoint_url + "&extra_include_linked_items_type={0}".format(
            cfg2.getItemTypeName())
        response = self.api_session.get(filter_endpoint_url)
        json = response.json()
        self.assertEqual(json['extra_include_linked_items_items_total'], 1)
        self.assertEqual(
            [linked_item['UID'] for linked_item in json["extra_include_linked_items"]],
            [cfg2_item_uid])
        # several filters
        filter_endpoint_url = filter_endpoint_url + "&extra_include_linked_items_review_state={0}".format(
            cfg2_item.query_state())
        response = self.api_session.get(filter_endpoint_url)
        json = response.json()
        self.assertEqual(json['extra_include_linked_items_items_total'], 1)
        self.assertEqual(
            [linked_item['UID'] for linked_item in json["extra_include_linked_items"]],
            [cfg2_item_uid])

        # we may ask specific linked items: "manual", "predecessor",
        # "predecessors", "successor", "successors" and "every_successors"
        # manual
        endpoint_url += "&extra_include_linked_items_mode=manual"
        response = self.api_session.get(endpoint_url)
        json = response.json()
        self.assertEqual(json['extra_include_linked_items_items_total'], 2)
        self.assertEqual(
            [linked_item['UID'] for linked_item in json["extra_include_linked_items"]],
            [item2_uid, item3_uid])
        # predecessor, no predecessor for item
        endpoint_url = endpoint_url.replace("manual", "predecessor")
        response = self.api_session.get(endpoint_url)
        json = response.json()
        self.assertEqual(json['extra_include_linked_items_items_total'], 0)
        self.assertEqual(json["extra_include_linked_items"], [])
        # get predecessor for cfg2_item
        endpoint_url = endpoint_url.replace(item_uid, cfg2_item_uid)
        response = self.api_session.get(endpoint_url)
        json = response.json()
        self.assertEqual(json['extra_include_linked_items_items_total'], 1)
        self.assertEqual(
            [linked_item['UID'] for linked_item in json["extra_include_linked_items"]],
            [new_item_uid])
        # predecessors
        endpoint_url = endpoint_url.replace("predecessor", "predecessors")
        response = self.api_session.get(endpoint_url)
        json = response.json()
        self.assertEqual(json['extra_include_linked_items_items_total'], 2)
        self.assertEqual(
            [linked_item['UID'] for linked_item in json["extra_include_linked_items"]],
            [item_uid, new_item_uid])
        # successor, no successor for cfg2_item
        endpoint_url = endpoint_url.replace("predecessors", "successor")
        response = self.api_session.get(endpoint_url)
        json = response.json()
        self.assertEqual(json['extra_include_linked_items_items_total'], 0)
        self.assertEqual(json["extra_include_linked_items"], [])
        # get successor for item
        response = self.api_session.get(endpoint_url.replace(cfg2_item_uid, item_uid))
        json = response.json()
        self.assertEqual(json['extra_include_linked_items_items_total'], 1)
        self.assertEqual(
            [linked_item['UID'] for linked_item in json["extra_include_linked_items"]],
            [new_item_uid])
        # successors, no successors for cfg2_item
        endpoint_url = endpoint_url.replace("successor", "successors")
        response = self.api_session.get(endpoint_url)
        json = response.json()
        self.assertEqual(json['extra_include_linked_items_items_total'], 0)
        self.assertEqual(json["extra_include_linked_items"], [])
        # get successors for item
        endpoint_url = endpoint_url.replace(cfg2_item_uid, item_uid)
        response = self.api_session.get(endpoint_url)
        json = response.json()
        self.assertEqual(json['extra_include_linked_items_items_total'], 1)
        self.assertEqual(
            [linked_item['UID'] for linked_item in json["extra_include_linked_items"]],
            [new_item_uid])
        # every_successors
        endpoint_url = endpoint_url.replace("successors", "every_successors")
        response = self.api_session.get(endpoint_url)
        json = response.json()
        self.assertEqual(json['extra_include_linked_items_items_total'], 2)
        self.assertEqual(
            [linked_item['UID'] for linked_item in json["extra_include_linked_items"]],
            [new_item_uid, cfg2_item_uid])
        # the extra_include_linked_items_fullobjects works as well, by default we get the summary
        self.assertFalse('proposingGroup' in json["extra_include_linked_items"][0])
        endpoint_url += "&extra_include_linked_items_fullobjects"
        response = self.api_session.get(endpoint_url)
        json = response.json()
        self.assertTrue('proposingGroup' in json["extra_include_linked_items"][0])

        # when item has several successors, "successor" is the last one
        transaction.begin()
        last_item = item.clone(setCurrentAsPredecessor=True)
        last_item_uid = last_item.UID()
        transaction.commit()
        mode_url_pattern = endpoint_url_pattern + "&extra_include_linked_items_mode={2}"
        for uid, mode, expected in (
            # first item of the chain
            (item_uid, "auto", [new_item_uid, cfg2_item_uid, last_item_uid]),
            (item_uid, "manual", [item2_uid, item3_uid]),
            (item_uid, "predecessor", []),
            (item_uid, "predecessors", []),
            (item_uid, "successor", [last_item_uid]),
            (item_uid, "successors", [new_item_uid, last_item_uid]),
            (item_uid, "every_successors", [new_item_uid, cfg2_item_uid, last_item_uid]),
            # item in the middle of the chain
            (new_item_uid, "auto", [item_uid, cfg2_item_uid]),
            (new_item_uid, "manual", []),
            (new_item_uid, "predecessor", [item_uid]),
            (new_item_uid, "predecessors", [item_uid]),
            (new_item_uid, "successor", [cfg2_item_uid]),
            (new_item_uid, "successors", [cfg2_item_uid]),
            (new_item_uid, "every_successors", [cfg2_item_uid]),
            # last item of the chain
            (cfg2_item_uid, "auto", [item_uid, new_item_uid]),
            (cfg2_item_uid, "manual", []),
            (cfg2_item_uid, "predecessor", [new_item_uid]),
            (cfg2_item_uid, "predecessors", [item_uid, new_item_uid]),
            (cfg2_item_uid, "successor", []),
            (cfg2_item_uid, "successors", []),
            (cfg2_item_uid, "every_successors", []),
            # an unknown mode is ignored
            (item_uid, "unknown", []),
        ):
            response = self.api_session.get(
                mode_url_pattern.format(self.portal_url, uid, mode))
            json = response.json()
            self.assertEqual(
                [linked_item['UID'] for linked_item in json["extra_include_linked_items"]],
                expected, (uid, mode))
            self.assertEqual(
                json['extra_include_linked_items_items_total'], len(expected), (uid, mode))
        # several modes, items are returned in the order of given modes
        several_modes_url = mode_url_pattern.format(
            self.portal_url, new_item_uid, "successor") + \
            "&extra_include_linked_items_mode=predecessor"
        response = self.api_session.get(several_modes_url)
        json = response.json()
        self.assertEqual(json['extra_include_linked_items_items_total'], 2)
        self.assertEqual(
            [linked_item['UID'] for linked_item in json["extra_include_linked_items"]],
            [cfg2_item_uid, item_uid])
        # a mode may be combined with a filter
        response = self.api_session.get(
            several_modes_url + "&extra_include_linked_items_type={0}".format(
                cfg2.getItemTypeName()))
        json = response.json()
        self.assertEqual(json['extra_include_linked_items_items_total'], 1)
        self.assertEqual(
            [linked_item['UID'] for linked_item in json["extra_include_linked_items"]],
            [cfg2_item_uid])

    def test_restapi_get_uid_include_choices_for(self):
        """Test parameter include_choices_for that receives a list of field names
           and will append the related vocabulary values to the response."""
        # MeetingItem + include_choices on organization (DX)
        endpoint_url_pattern = "{0}/@get?UID={1}&include_choices_for=category" \
            "&include_choices_for=associatedGroups" \
            "&include_choices_for=title" \
            "&extra_include=proposing_group" \
            "&extra_include_proposing_group_include_choices_for=item_advice_states" \
            "&extra_include_proposing_group_include_choices_for=organization_type"

        endpoint_url = endpoint_url_pattern.format(
            self.portal_url, self.item1_uid)
        response = self.api_session.get(endpoint_url)
        json = response.json()
        self.assertEqual([elt['token'] for elt in json["category__choices"]],
                         [u'development', u'events', u'research'])
        self.assertEqual([elt['title'] for elt in json["associatedGroups__choices"]],
                         [u'Developers', u'Vendors'])
        # fields that do not have a vocabulary are ignored
        self.assertFalse("title__choices" in json)
        # field organization.item_advice_states is not readable so not returned
        self.assertFalse("item_advice_states__choices" in
                         json["extra_include_proposing_group"])
        # but field organization_type is readable so included
        self.assertEqual(
            json["extra_include_proposing_group"]["organization_type__choices"],
            [{u'token': u'default', u'title': u'D\xe9faut'}])

        # query the MeetingConfig (include_choices on an AT)
        endpoint_url_pattern = "{0}/@get?UID={1}&include_choices_for=usedItemAttributes"
        endpoint_url = endpoint_url_pattern.format(
            self.portal_url, self.meetingConfig.UID())
        response = self.api_session.get(endpoint_url)
        json = response.json()
        self.assertTrue(
            {u'title': u'Description (description)', u'token': u'description'}
            in json["usedItemAttributes__choices"])
        self.assertTrue(
            {u'title': u'Classifier (classifier)', u'token': u'classifier'}
            in json["usedItemAttributes__choices"])
        self.assertTrue(
            {u'title': u'Checklist (textCheckList)', u'token': u'textCheckList'}
            in json["usedItemAttributes__choices"])

    def test_restapi_extra_include_config(self):
        """Test parameter `extra_include` with value `config`"""
        endpoint_url = "{0}/@get?UID={1}&extra_include=config".format(
            self.portal_url, self.item1_uid
        )
        response = self.api_session.get(endpoint_url)
        json = response.json()
        self.assertTrue("extra_include_config" in json.keys())
        self.assertEqual("MeetingConfig", json["extra_include_config"]["@type"])
        self.assertEqual("plonemeeting-assembly", json["extra_include_config"]["id"])
        self.assertEqual("PloneMeeting assembly", json["extra_include_config"]["title"])

    def test_restapi_item_title_anonymized(self):
        """By default item's title is anonymized"""
        # not confidential, catalog brain
        endpoint_url = "{0}/@get?UID={1}".format(
            self.portal_url, self.item1_uid
        )
        response = self.api_session.get(endpoint_url)
        json = response.json()
        self.assertFalse("title_html" in json)
        self.assertEqual(json["title"], self.item1.Title())
        # not confidential, object
        endpoint_url = "{0}/@get?UID={1}&fullobjects".format(
            self.portal_url, self.item1_uid
        )
        response = self.api_session.get(endpoint_url)
        json = response.json()
        self.assertFalse("title_html" in json)
        self.assertEqual(json["title"], self.item1.Title())
        # confidential, catalog brain
        self.api_session.auth = ("pmCreator2", DEFAULT_USER_PASSWORD)
        endpoint_url = "{0}/@get?UID={1}".format(
            self.portal_url, self.item2_uid
        )
        response = self.api_session.get(endpoint_url)
        json = response.json()
        self.assertEqual(json["title"], u'My title [[DGPR]]')
        self.assertEqual(
            json["title_html"],
            u'<p>My title <span class="pm-anonymize"></span></p>')
        # confidential, object
        endpoint_url = "{0}/@get?UID={1}&fullobjects".format(
            self.portal_url, self.item2_uid
        )
        response = self.api_session.get(endpoint_url)
        json = response.json()
        self.assertEqual(json["title"], u'My title [[DGPR]]')
        self.assertEqual(
            json["title_html"],
            u'<p>My title <span class="pm-anonymize"></span></p>')
        # passing specific parameters, parameters starting with anonymize_raw_text_
        # will be used for the raw title returned in 'title' and parameters
        # starting with anonymize_raw_text_html_ will be used for the
        # html title returned in 'title_html'
        endpoint_url = "{0}/@get?UID={1}&fullobjects&anonymize_raw_text_new_text=" \
            "New text parameter&anonymize_raw_text_html_xhtml_anonymize_value_format=" \
            "<span class=\"pm-anonymize\">{{0}}</span>&anonymize_raw_text_html_new_text=" \
            "New XHTML text".format(
                self.portal_url, self.item2_uid
        )
        response = self.api_session.get(endpoint_url)
        json = response.json()
        self.assertEqual(json["title"], u'My title New text parameter')
        self.assertEqual(
            json["title_html"],
            u'<p>My title <span class="pm-anonymize">New XHTML text</span></p>')


def test_suite():
    from unittest import TestSuite, makeSuite

    suite = TestSuite()
    # add a prefix to avoid every PM tests to be executed
    suite.addTest(makeSuite(TestServiceGetUid, prefix="test_restapi_"))
    return suite
