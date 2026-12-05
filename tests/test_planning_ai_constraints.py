import io
import json

from deployment.demo_app import planning_ai


def test_planning_model_can_only_select_allowlisted_candidate_and_cannot_supply_explanation(monkeypatch):
    settings={"enabled":True,"provider":"openrouter","api_key":"test-only","base_url":"https://example.invalid/v1",
        "model":"google/gemma-4-31b-it:free","fallback_models":[]}
    monkeypatch.setattr(planning_ai,"advisory_settings",lambda:settings)
    requests=[]
    def response(request,timeout):
        requests.append(json.loads(request.data))
        content={"suggested_month":"2027-02","reason_points":["Hallucinated claim: patient is safe to wait."],"clinical_advice":"Invented advice"}
        return io.BytesIO(json.dumps({"choices":[{"message":{"content":json.dumps(content)}}]}).encode())
    monkeypatch.setattr(planning_ai.urllib.request,"urlopen",response)
    result=planning_ai.choose("Choose a month","safe-context","suggested_month",{"2027-01","2027-02"})
    assert result["suggested_month"]=="2027-02"
    assert "reason_points" not in result and "clinical_advice" not in result
    assert "deterministic evidence/capacity reasons" in result["integration_status"]
    assert requests[0]["response_format"]=={"type":"json_object"}


def test_planning_model_cannot_choose_outside_allowlist(monkeypatch):
    settings={"enabled":True,"provider":"openrouter","api_key":"test-only","base_url":"https://example.invalid/v1",
        "model":"google/gemma-4-31b-it:free","fallback_models":[]}
    monkeypatch.setattr(planning_ai,"advisory_settings",lambda:settings)
    monkeypatch.setattr(planning_ai.urllib.request,"urlopen",lambda *a,**kw:io.BytesIO(json.dumps({"choices":[{"message":{"content":"{\"suggested_month\":\"2099-01\"}"}}]}).encode()))
    result=planning_ai.choose("Choose a month","context","suggested_month",{"2027-01"})
    assert "suggested_month" not in result
    assert result["provider"]=="local_planning_rules"
