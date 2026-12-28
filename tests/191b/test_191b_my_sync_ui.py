import json, pathlib, subprocess, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]
HTML = (ROOT / "site/extra/my/index.html").read_text(encoding="utf-8")

class T(unittest.TestCase):
    def test_ui_present(self):
        for token in ["동기화 · 백업", "data-sync-export", "data-sync-copy", 'id="sync-file"',
                      'id="sync-paste"', "data-sync-paste-check", 'id="sync-preview"',
                      "data-sync-merge", "data-sync-replace", "data-sync-cancel",
                      'id="sync-status"', "탭 간 실시간 동기화 켜짐"]:
            self.assertIn(token, HTML)
        self.assertNotIn("이 브라우저에만 저장 · 동기화 없음", HTML)

    def test_logic_node(self):
        start = HTML.index("var SYNC_META_KEY")
        end = HTML.index("/* ================================================================ 이벤트 */")
        module = HTML[start:end]
        harness = """
var LS={favs:"nexa:favs:v1",visited:"nexa:visited:v1",tasks:"nexa:my:tasks:v1",codesUsed:"nexa:codes:used",codesReported:"nexa:codes:reportedExpired",roster:"nexa:sp:roster:v1",party:"nexa:sp:party:v1",calGames:"nexa:cal:games",partyNote:"nexa:my:party:note:v1",scope:"nexa:my:scope:v1",tasksLeft:"nexa:my:tasks:left:v1"};
var store={"nexa:favs:v1":'["lol"]'};
var window={localStorage:{getItem:k=>k in store?store[k]:null,setItem:(k,v)=>{store[k]=String(v)},removeItem:k=>{delete store[k]}}};
function readRaw(k){return k in store?store[k]:null}
function readJSON(k,f){try{return JSON.parse(store[k])}catch(e){return f}}
function writeJSON(k,v){store[k]=JSON.stringify(v);return true}
function kstParts(d){return{y:"2026",m:"12",d:"28",h:"18",mi:"00"}}
function esc(s){return String(s)}
function $(id){return null}
function showToast(m){}
function legacyCopy(t,d,f){f()}
function refreshFromStorage(){}
""" + module + """
var out={};
out.payload=syncExportPayload();
out.bad=syncParsePayload("not json").error;
out.wrongApp=syncParsePayload(JSON.stringify({app:"x",keys:{}})).error;
out.parsed=syncParsePayload(JSON.stringify({app:"nexa-my-backup",version:1,exportedAt:"2026-12-28T00:00:00Z",keys:{"nexa:favs:v1":'["tft","lol"]',"evil:key":"x","nexa:my:theme":"dark","nexa:my:party:note:v1":123}}));
out.mergeArr=syncMergeValues('["lol","wuwa"]','["tft","lol"]');
out.mergeObj=syncMergeValues('{"dailyDone":{"a":true},"n":1}','{"dailyDone":{"b":true},"n":2}');
out.mergePlain=syncMergeValues("old note","new note");
out.mergeNull=syncMergeValues(null,'["tft"]');
out.tooBig=syncParsePayload("x".repeat(600000)).error;
console.log(JSON.stringify(out));
"""
        r = subprocess.run(["node", "-e", harness], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertEqual(out["payload"]["app"], "nexa-my-backup")
        self.assertEqual(out["payload"]["keys"], {"nexa:favs:v1": '["lol"]'})
        self.assertTrue(out["bad"] and out["wrongApp"] and out["tooBig"])
        self.assertEqual(out["parsed"]["keys"], {"nexa:favs:v1": '["tft","lol"]'})
        self.assertEqual(out["parsed"]["ignored"], 3)
        self.assertEqual(json.loads(out["mergeArr"]), ["tft", "lol", "wuwa"])
        self.assertEqual(json.loads(out["mergeObj"]), {"dailyDone": {"a": True, "b": True}, "n": 2})
        self.assertEqual(out["mergePlain"], "new note")
        self.assertEqual(out["mergeNull"], '["tft"]')

if __name__ == "__main__":
    unittest.main()
