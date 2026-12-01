import unittest
from pathlib import Path
from jinja2 import Environment, DictLoader, ChoiceLoader, FileSystemLoader

class DashboardDisclosuresTests(unittest.TestCase):
    def test_four_top_metrics_and_only_status_section_collapsed(self):
        root=Path(__file__).resolve().parents[1]/"app"/"templates"
        env=Environment(loader=ChoiceLoader([DictLoader({"admin/layout.html":"{% block title %}{% endblock %}{% block content %}{% endblock %}"}),FileSystemLoader(root)]))
        env.globals["url_for"]=lambda endpoint,**kw:"/"+endpoint
        stats=dict(total_enquiries=5,total_messages=3,drafts=1,new_enquiries=2,closed_enquiries=3,new_messages=1,closed_messages=2,active_quotes=4,trash_quotes=6)
        html=env.get_template("admin/dashboard/index.html").render(stats=stats,quotes={"accepted":2},amounts={"open":0,"accepted":0,"archived_accepted":0},value_counts={"open":0,"accepted":0,"archived_accepted":0},invalid_amounts=0,trend=[],peak=1,recent=[],format_inr=str,mail_ready=True)
        self.assertEqual(html.split("<details",1)[0].count('class="dashboard-metric"'),4)
        self.assertEqual(html.count('<details class="dashboard-disclosure">'),1)
        self.assertEqual(html.count("</details>"),1)
        collapsed, visible = html.split("</details>",1)
        self.assertIn("Request and quotation status",collapsed)
        self.assertEqual(collapsed.count('class="dashboard-status-tile"'),6)
        for section in ("Current open offer value", "Current accepted quotation value", "Archived accepted quotation value", "Last 7 days", "Quotation pipeline", "Latest customer activity", "Catalogue and resources", "Quick actions"):
            self.assertIn(section,visible)
        self.assertEqual(html.count('class="dashboard-status-tile"'),6)
