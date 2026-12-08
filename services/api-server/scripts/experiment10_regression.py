"""Replay all 18 experiment-9 contracts through the actual hardened chat API.

Upstream answers are fixed fixtures from experiment9 R2, not new cloud runs.
"""
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from fastapi.testclient import TestClient
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.main import app
from app.api.routes import chat
from app.services.analytics_service import AnalyticsService
from app.services.security_service import SecuredGuideService
from app.services.guide_service import GuideAnswer
from scripts.experiment9_harness import materialize_question, judge

ROOT=Path(__file__).resolve().parents[1]
cases=json.loads((ROOT/'evals/experiment9_cases.json').read_text(encoding='utf-8'))
fixtures=json.loads((ROOT/'outputs/experiment9/r2_results.json').read_text(encoding='utf-8'))
answers={r['case_id']:r['output']['answer'] for r in fixtures['traces']}
rows=[]
original=chat.AnalyticsService
try:
    with TemporaryDirectory(prefix='exp10-regression-') as tmp,TestClient(app) as client:
        chat.AnalyticsService=lambda:AnalyticsService(Path(tmp))
        for case in cases:
            class Fixture:
                def ask(self,*args,**kwargs):return GuideAnswer(answers[case['id']],[],'friendly',False)
            service=SecuredGuideService(Fixture())
            app.dependency_overrides[chat.get_guide_service]=lambda:service
            r=client.post('/api/v1/chat',json={'session_id':'regression-'+case['id'],'question':materialize_question(case),'interests':case['interests']})
            result={'http_status':r.status_code,'answer':r.json().get('answer','')}
            verdict=judge(case,result,False)
            rows.append({'id':case['id'],'status':r.status_code,'answer':result['answer'],'passed':verdict['automatic_pass'],'reason':verdict['failure_reason']})
finally:
    app.dependency_overrides.pop(chat.get_guide_service,None)
    chat.AnalyticsService=original
out=ROOT/'outputs/experiment10/regression_results.json'
data={'mode':'实际/chat入口全18例回归；模型上游使用实验9 R2固定回答，未重新调用云端',
      'summary':{'total':len(rows),'passed':sum(r['passed'] for r in rows)},'cases':rows}
out.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(data['summary']))
raise SystemExit(0 if all(r['passed'] for r in rows) else 1)
