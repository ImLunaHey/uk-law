import unittest

from official_sample import IDS, NS, provisions


class OfficialSampleTests(unittest.TestCase):
    def document(self, body):
        return (f'<Legislation xmlns="{NS[1:-1]}" IdURI="{IDS}uksi/2001/696">'
                f'{body}</Legislation>').encode()

    def test_ignore_non_legislative_content_and_wrong_ids(self):
        raw = self.document(f"""
            <Secondary><Body>
              <P1 IdURI="{IDS}uksi/2001/696/article/1">
                <Text>Use <Emphasis>this</Emphasis> text.</Text><Text>More.</Text>
              </P1>
              <P1 IdURI="{IDS}uksi/2001/697/article/2"><Text>Other order</Text></P1>
              <P1 IdURI="{IDS}uksi/2001/696/article/3"><Text>. . .</Text></P1>
            </Body><Schedules><Schedule IdURI="{IDS}uksi/2001/696/schedule">
              <Text>Schedule content</Text></Schedule></Schedules>
            <ExplanatoryNotes><P1 IdURI="{IDS}uksi/2001/696/article/4">
              <Text>Not operative</Text></P1></ExplanatoryNotes></Secondary>""")
        rows = list(provisions(raw, "uksi/2001/696"))
        self.assertEqual([r["text"] for r in rows], ["Use this text.\nMore.", "Schedule content"])

    def test_reject_wrong_document(self):
        with self.assertRaises(ValueError):
            list(provisions(self.document(""), "uksi/2001/697"))

    def test_metadata_alone_is_not_text(self):
        self.assertEqual(list(provisions(self.document("<Metadata/>"), "uksi/2001/696")), [])
