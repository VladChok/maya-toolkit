import unittest
from unittest.mock import patch

from maya_toolkit.forge.observations import review_observations


class ForgeObservations(unittest.TestCase):
    def setUp(self):
        self.package = dict(package_id='capture', meshes={'shape': {'material_faces': {}}},
                            materials={}, images={'front': {'view': 'Front', 'mode': 'textured'}},
                            inspector={'issues': []}, pair_checks=[], asset_profile={'symmetry_intent': 'unknown'})
        self.item = dict(kind='paint_asymmetry', hypothesis='Different colors',
                         subjects=['shape'], images=['front'], confidence=1.)

    def review(self, item, pin='capture'):
        with patch('maya_toolkit.forge.observations.open_package', return_value=(self.package, {})):
            return review_observations('folder', pin, dict(package_id='capture', hypotheses=[item]))

    def test_one_view_stays_in_review_even_at_full_confidence(self):
        report = self.review(self.item)
        self.assertEqual(report['issues'][0]['status'], 'REVIEW')
        self.assertTrue(report['issues'][0]['requires_human_review'])
        self.assertEqual(report['issues'][0]['provider_confidence'], 1.)
        self.assertEqual(report['actions'], [])

    def test_unknown_command_confidence_and_foreign_capture(self):
        for item in (dict(self.item, command='repair'), dict(self.item, confidence=float('nan')),
                     dict(self.item, confidence=True)):
            with self.subTest(item=item), self.assertRaises(ValueError):
                self.review(item)
        with self.assertRaises(ValueError):
            self.review(self.item, 'other')
