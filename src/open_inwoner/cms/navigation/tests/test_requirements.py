from unittest import mock

from django.test import SimpleTestCase, TestCase

from open_inwoner.cms.navigation import requirements
from open_inwoner.cms.navigation.requirements import REQUIREMENTS, Requirements
from open_inwoner.cms.products.cms_apps import ProductsApphook
from open_inwoner.cms.profile.cms_appconfig import ProfileConfig
from open_inwoner.cms.tests.cms_tools import create_apphook_page
from open_inwoner.configurations.models import SiteConfiguration
from open_inwoner.pdc.tests.factories import ProductFactory, QuestionFactory
from open_inwoner.soap.tests.factories import SoapServiceFactory
from open_inwoner.ssd.models import SSDConfig


class RequirementTests(TestCase):
    def test_faq_questions_exist(self):
        self.assertFalse(REQUIREMENTS["faq_questions_exist"]())

        QuestionFactory(product=ProductFactory())
        self.assertFalse(REQUIREMENTS["faq_questions_exist"]())

        QuestionFactory()
        self.assertTrue(REQUIREMENTS["faq_questions_exist"]())

    def test_ssd_configured(self):
        self.assertFalse(REQUIREMENTS["ssd_configured"]())

        config = SSDConfig.get_solo()
        config.service = SoapServiceFactory()
        config.save()
        self.assertTrue(REQUIREMENTS["ssd_configured"]())

    def test_login_shown(self):
        self.assertTrue(REQUIREMENTS["login_shown"]())

        config = SiteConfiguration.get_solo()
        config.login_show = False
        config.save()
        self.assertFalse(REQUIREMENTS["login_shown"]())

    def test_products_published(self):
        self.assertFalse(REQUIREMENTS["products_published"]())

        create_apphook_page(ProductsApphook)
        self.assertTrue(REQUIREMENTS["products_published"]())

    def test_profile_section_defaults_without_app_config(self):
        # the defaults of the ProfileConfig fields
        self.assertTrue(REQUIREMENTS["profile_section:questions"]())
        self.assertFalse(REQUIREMENTS["profile_section:appointments"]())

    def test_profile_section_follows_app_config(self):
        ProfileConfig.objects.create(
            namespace="profile", questions=False, appointments=True
        )

        self.assertFalse(REQUIREMENTS["profile_section:questions"]())
        self.assertTrue(REQUIREMENTS["profile_section:appointments"]())


class RequirementsTests(SimpleTestCase):
    def test_each_requirement_checked_once(self):
        check = mock.Mock(return_value=True)

        with mock.patch.dict(requirements.REQUIREMENTS, {"test": check}):
            met = Requirements()

            self.assertTrue(met.met("test"))
            self.assertTrue(met.all_met(["test", "test"]))

        check.assert_called_once_with()

    def test_all_met(self):
        checks = {"yes": lambda: True, "no": lambda: False}

        with mock.patch.dict(requirements.REQUIREMENTS, checks):
            met = Requirements()

            self.assertTrue(met.all_met([]))
            self.assertTrue(met.all_met(["yes"]))
            self.assertFalse(met.all_met(["yes", "no"]))
