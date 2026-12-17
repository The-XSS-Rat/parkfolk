"""Writes the Parkfolk JMeter plans (../*.jmx) from one place so they stay consistent.

    python3 perf/jmeter/tools/build_plans.py

The .jmx files are committed, so you only need this after changing a plan here. You can also edit
the .jmx files in the JMeter GUI; just know that running this script again overwrites them.
Standard library only.
"""
from __future__ import annotations

import json
from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path(__file__).resolve().parent.parent

# ------------------------------------------------------------------ tiny XML tree


class N:
    """One JMeter test element plus the hashTree of its children."""

    def __init__(self, tag: str, attrs: dict, props: str, children: list[N] | None = None):
        self.tag, self.attrs, self.props, self.children = tag, attrs, props, children or []

    def render(self, ind: int) -> str:
        pad = "  " * ind
        a = " ".join(f'{k}="{escape(v, {chr(34): "&quot;"})}"' for k, v in self.attrs.items())
        head = f"{pad}<{self.tag} {a}"
        body = (f"{head}>\n{self.props}{pad}</{self.tag}>\n" if self.props.strip() else f"{head}/>\n")
        if self.children:
            kids = "".join(c.render(ind + 1) for c in self.children)
            return body + f"{pad}<hashTree>\n{kids}{pad}</hashTree>\n"
        return body + f"{pad}<hashTree/>\n"


def _p(kind: str, name: str, value) -> str:
    if kind == "bool":
        value = "true" if value else "false"
    return f'<{kind}Prop name="{name}">{escape(str(value))}</{kind}Prop>'


def props(*items: str, ind: int = 0) -> str:
    return "".join(f"{'  ' * ind}{x}\n" for x in items)


def el(tag: str, gui: str, name: str, items: list[str], children=None, enabled: bool = True) -> N:
    attrs = {"guiclass": gui, "testclass": tag, "testname": name, "enabled": "true" if enabled else "false"}
    return N(tag, attrs, props(*items), children)


def args_xml(pairs: list[tuple[str, str]], name: str = "Arguments.arguments") -> str:
    rows = "".join(
        f'<elementProp name="{escape(k)}" elementType="Argument">'
        f'{_p("string", "Argument.name", k)}{_p("string", "Argument.value", v)}'
        f'{_p("string", "Argument.metadata", "=")}</elementProp>'
        for k, v in pairs)
    return f'<collectionProp name="{name}">{rows}</collectionProp>'


# ------------------------------------------------------------------ elements


def test_plan(name: str, comment: str, children: list[N]) -> str:
    tp = el("TestPlan", "TestPlanGui", name, [
        _p("string", "TestPlan.comments", comment),
        _p("bool", "TestPlan.functional_mode", False),
        _p("bool", "TestPlan.tearDown_on_shutdown", True),
        _p("bool", "TestPlan.serialize_threadgroups", False),
        '<elementProp name="TestPlan.user_defined_variables" elementType="Arguments" guiclass="ArgumentsPanel" '
        'testclass="Arguments" testname="User Defined Variables" enabled="true">'
        '<collectionProp name="Arguments.arguments"/></elementProp>',
    ], children)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<jmeterTestPlan version="1.2" properties="5.0" jmeter="5.6.3">\n'
            "  <hashTree>\n" + tp.render(2) + "  </hashTree>\n</jmeterTestPlan>\n")


def settings(extra: list[tuple[str, str]] | None = None) -> N:
    """Run settings; every value can be overridden on the command line with -Jname=value."""
    base = [
        ("host", "${__P(host,127.0.0.1)}"),
        ("port", "${__P(port,8000)}"),
        ("protocol", "${__P(protocol,http)}"),
        ("timeout_ms", "${__P(timeout_ms,120000)}"),
        ("sla_read_ms", "${__P(sla_read_ms,500)}"),
        ("sla_write_ms", "${__P(sla_write_ms,1500)}"),
    ]
    return el("Arguments", "ArgumentsPanel", "Run settings (override with -Jname=value)",
              [args_xml(base + (extra or []))])


def http_defaults() -> N:
    return el("ConfigTestElement", "HttpDefaultsGui", "HTTP Request Defaults", [
        '<elementProp name="HTTPsampler.Arguments" elementType="Arguments" guiclass="HTTPArgumentsPanel" '
        'testclass="Arguments" testname="User Defined Variables" enabled="true">'
        '<collectionProp name="Arguments.arguments"/></elementProp>',
        _p("string", "HTTPSampler.domain", "${host}"),
        _p("string", "HTTPSampler.port", "${port}"),
        _p("string", "HTTPSampler.protocol", "${protocol}"),
        _p("string", "HTTPSampler.contentEncoding", "UTF-8"),
        _p("string", "HTTPSampler.connect_timeout", "5000"),
        _p("string", "HTTPSampler.response_timeout", "${timeout_ms}"),
        _p("string", "HTTPSampler.implementation", "HttpClient4"),
    ])


def headers(name: str, pairs: list[tuple[str, str]]) -> N:
    rows = "".join(
        f'<elementProp name="" elementType="Header">{_p("string", "Header.name", k)}'
        f'{_p("string", "Header.value", v)}</elementProp>' for k, v in pairs)
    return el("HeaderManager", "HeaderPanel", name, [f'<collectionProp name="HeaderManager.headers">{rows}</collectionProp>'])


JSON_HEADERS = headers("JSON headers", [("Content-Type", "application/json"), ("Accept", "application/json")])


def session_header(var: str, name: str = "Session cookie") -> N:
    # Sessions come from data/sessions.csv (made by 00-seed-users.jmx), so the login limit is never hit.
    return headers(name, [("Cookie", f"session=${{{var}}}")])


def cookie_manager() -> N:
    return el("CookieManager", "CookiePanel", "HTTP Cookie Manager", [
        '<collectionProp name="CookieManager.cookies"/>',
        _p("bool", "CookieManager.clearEachIteration", True),
        _p("bool", "CookieManager.controlledByThreadGroup", False),
    ])


def csv_users(names: str = "username,token", name: str = "Seeded sessions") -> N:
    return el("CSVDataSet", "TestBeanGUI", name, [
        _p("string", "filename", "${__P(sessions_csv,data/sessions.csv)}"),
        _p("string", "fileEncoding", "UTF-8"),
        _p("string", "variableNames", names),
        _p("bool", "ignoreFirstLine", True),
        _p("string", "delimiter", ","),
        _p("bool", "quotedData", False),
        _p("bool", "recycle", True),
        _p("bool", "stopThread", False),
        _p("string", "shareMode", "shareMode.all"),
    ])


def thread_group(name: str, threads: str, ramp: str, children: list[N], *, duration: str | None = None,
                 loops: str = "-1", on_error: str = "continue", kind: str = "ThreadGroup") -> N:
    gui = {"ThreadGroup": "ThreadGroupGui", "SetupThreadGroup": "SetupThreadGroupGui"}[kind]
    items = [
        _p("string", "ThreadGroup.on_sample_error", on_error),
        '<elementProp name="ThreadGroup.main_controller" elementType="LoopController" guiclass="LoopControlPanel" '
        'testclass="LoopController" testname="Loop Controller" enabled="true">'
        + _p("bool", "LoopController.continue_forever", False)
        + _p("string", "LoopController.loops", loops) + "</elementProp>",
        _p("string", "ThreadGroup.num_threads", threads),
        _p("string", "ThreadGroup.ramp_time", ramp),
        _p("bool", "ThreadGroup.scheduler", duration is not None),
        _p("string", "ThreadGroup.duration", duration or ""),
        _p("string", "ThreadGroup.delay", ""),
        _p("bool", "ThreadGroup.same_user_on_next_iteration", True),
    ]
    return el(kind, gui, name, items, children)


def http(name: str, method: str, path: str, body: str | None = None, children: list[N] | None = None) -> N:
    if body is None:
        args = ('<elementProp name="HTTPsampler.Arguments" elementType="Arguments" guiclass="HTTPArgumentsPanel" '
                'testclass="Arguments" testname="User Defined Variables" enabled="true">'
                '<collectionProp name="Arguments.arguments"/></elementProp>')
        raw = []
    else:
        args = ('<elementProp name="HTTPsampler.Arguments" elementType="Arguments">'
                '<collectionProp name="Arguments.arguments"><elementProp name="" elementType="HTTPArgument">'
                + _p("bool", "HTTPArgument.always_encode", False) + _p("string", "Argument.value", body)
                + _p("string", "Argument.metadata", "=") + "</elementProp></collectionProp></elementProp>")
        raw = [_p("bool", "HTTPSampler.postBodyRaw", True)]
    return el("HTTPSamplerProxy", "HttpTestSampleGui", name, raw + [
        args,
        _p("string", "HTTPSampler.domain", ""),
        _p("string", "HTTPSampler.port", ""),
        _p("string", "HTTPSampler.protocol", ""),
        _p("string", "HTTPSampler.path", path),
        _p("string", "HTTPSampler.method", method),
        _p("bool", "HTTPSampler.follow_redirects", True),
        _p("bool", "HTTPSampler.auto_redirects", False),
        _p("bool", "HTTPSampler.use_keepalive", True),
        _p("bool", "HTTPSampler.DO_MULTIPART_POST", False),
    ], children)


def expect(codes: str = "200") -> N:
    """Response code check. For codes other than 200 JMeter's own 4xx failure flag is ignored."""
    regex = "|" in codes
    test_type = 1 if regex else 8  # 1 = matches (whole-string regex), 8 = equals
    plain_ok = codes == "200"
    return el("ResponseAssertion", "AssertionGui", f"status {codes}", [
        '<collectionProp name="Asserion.test_strings">' + _p("string", "0", codes) + "</collectionProp>",
        _p("string", "Assertion.custom_message", ""),
        _p("string", "Assertion.test_field", "Assertion.response_code"),
        _p("bool", "Assertion.assume_success", not plain_ok),
        _p("int", "Assertion.test_type", test_type),
    ])


def sla(var: str = "sla_read_ms") -> N:
    return el("DurationAssertion", "DurationAssertionGui", f"within ${{{var}}} ms", [
        _p("string", "DurationAssertion.duration", f"${{{var}}}")])


def json_has(path: str) -> N:
    return el("JSONPathAssertion", "JSONPathAssertionGui", f"has {path}", [
        _p("string", "JSON_PATH", path),
        _p("string", "EXPECTED_VALUE", ""),
        _p("bool", "JSONVALIDATION", False),
        _p("bool", "EXPECT_NULL", False),
        _p("bool", "INVERT", False),
        _p("bool", "ISREGEX", False),
    ])


def json_extract(names: str, paths: str, defaults: str) -> N:
    return el("JSONPostProcessor", "JSONPostProcessorGui", f"extract {names}", [
        _p("string", "JSONPostProcessor.referenceNames", names),
        _p("string", "JSONPostProcessor.jsonPathExprs", paths),
        _p("string", "JSONPostProcessor.match_numbers", ";".join("1" for _ in names.split(";"))),
        _p("string", "JSONPostProcessor.defaultValues", defaults),
    ])


def header_regex(var: str, regex: str) -> N:
    return el("RegexExtractor", "RegexExtractorGui", f"extract {var} from Set-Cookie", [
        _p("string", "RegexExtractor.useHeaders", "true"),
        _p("string", "RegexExtractor.refname", var),
        _p("string", "RegexExtractor.regex", regex),
        _p("string", "RegexExtractor.template", "$1$"),
        _p("string", "RegexExtractor.default", "NOT_FOUND"),
        _p("string", "RegexExtractor.match_number", "1"),
    ])


def groovy(kind: str, name: str, script: str) -> N:
    return el(kind, "TestBeanGUI", name, [
        _p("string", "scriptLanguage", "groovy"),
        _p("string", "parameters", ""),
        _p("string", "filename", ""),
        _p("string", "cacheKey", "true"),
        _p("string", "script", script.strip() + "\n"),
    ])


def pre(name: str, script: str) -> N:
    return groovy("JSR223PreProcessor", name, script)


def post(name: str, script: str) -> N:
    return groovy("JSR223PostProcessor", name, script)


def think() -> N:
    return el("UniformRandomTimer", "UniformRandomTimerGui", "Think time", [
        _p("string", "ConstantTimer.delay", "${__P(think_ms,300)}"),
        _p("string", "RandomTimer.range", "${__P(think_range_ms,700)}"),
    ])


def pause(ms: str, name: str = "Pause") -> N:
    return el("ConstantTimer", "ConstantTimerGui", name, [_p("string", "ConstantTimer.delay", ms)])


def simple(name: str, children: list[N]) -> N:
    return el("GenericController", "LogicControllerGui", name, [], children)


def once(name: str, children: list[N]) -> N:
    return el("OnceOnlyController", "OnceOnlyControllerGui", name, [], children)


def loop(name: str, count: str, children: list[N]) -> N:
    return el("LoopController", "LoopControlPanel", name, [
        _p("bool", "LoopController.continue_forever", True), _p("string", "LoopController.loops", count)], children)


def when(name: str, cond: str, children: list[N]) -> N:
    return el("IfController", "IfControllerPanel", name, [
        _p("string", "IfController.condition", cond),
        _p("bool", "IfController.evaluateAll", False),
        _p("bool", "IfController.useExpression", True)], children)


def while_(name: str, cond: str, children: list[N]) -> N:
    return el("WhileController", "WhileControllerGui", name, [_p("string", "WhileController.condition", cond)], children)


def transaction(name: str, children: list[N], include_timers: bool = False) -> N:
    return el("TransactionController", "TransactionControllerGui", name, [
        _p("bool", "TransactionController.includeTimers", include_timers),
        _p("bool", "TransactionController.parent", False)], children)


def listeners() -> list[N]:
    save = ("<objProp><name>saveConfig</name><value class=\"SampleSaveConfiguration\">"
            "<time>true</time><latency>true</latency><timestamp>true</timestamp><success>true</success>"
            "<label>true</label><code>true</code><message>true</message><threadName>true</threadName>"
            "<dataType>true</dataType><encoding>false</encoding><assertions>true</assertions>"
            "<subresults>true</subresults><responseData>false</responseData><samplerData>false</samplerData>"
            "<xml>false</xml><fieldNames>true</fieldNames><responseHeaders>false</responseHeaders>"
            "<requestHeaders>false</requestHeaders><responseDataOnError>false</responseDataOnError>"
            "<saveAssertionResultsFailureMessage>true</saveAssertionResultsFailureMessage>"
            "<assertionsResultsToSave>0</assertionsResultsToSave><bytes>true</bytes><sentBytes>true</sentBytes>"
            "<url>true</url><threadCounts>true</threadCounts><idleTime>true</idleTime><connectTime>true</connectTime>"
            "</value></objProp>")
    out = []
    for gui, name, on in (("SummaryReport", "Summary Report", True),
                          ("StatVisualizer", "Aggregate Report", True),
                          ("ViewResultsFullVisualizer", "View Results Tree (debug only, keep disabled under load)", False)):
        out.append(el("ResultCollector", gui, name, [
            _p("bool", "ResultCollector.error_logging", False), save, _p("string", "filename", "")], enabled=on))
    return out


# ------------------------------------------------------------------ shared steps and payloads

SMALL_BUILD = json.dumps({"actions": [
    {"type": "build_path", "tiles": [[20, y] for y in range(12, 36)]},
    {"type": "place", "key": "carousel", "x": 19, "y": 9},
    {"type": "place", "key": "burger_stall", "x": 21, "y": 30},
    {"type": "build_path", "tiles": [[21, 31]]},
]}, separators=(",", ":"))

# Generated from the balance bot's layout and checked against the park rules: a path spine,
# six shops, four rides on queue stubs, scenery and staff, leaving about $219k of the easy start money.
BIG_BUILD = (Path(__file__).with_name("big_build.json")).read_text().strip()

SIDE_BUILD = json.dumps({"actions": [
    {"type": "build_path", "tiles": [[30, 5], [31, 5], [32, 5]]},
    {"type": "place", "key": "bench", "x": 31, "y": 4},
    {"type": "set_staff", "role": "entertainer", "count": 1},
]}, separators=(",", ":"))


def new_game_body(mode: str = "solo", months: str = "${__P(months,12)}") -> str:
    return ('{"name":"perf ${__threadNum}-${__time(HHmmss,)}","mode":"' + mode +
            '","scenario":"${__P(scenario,meadow)}","difficulty":"${__P(difficulty,easy)}","max_months":' + months + "}")


def create_game(mode: str = "solo", months: str = "${__P(months,12)}", label: str = "POST /api/games (create)") -> N:
    return http(label, "POST", "/api/games", new_game_body(mode, months), [
        NEW_GAME_VARS, expect(), sla("sla_write_ms"),
        json_extract("gid;invite_code;cur_month", "$.id;$.invite_code;$.month", "NOT_FOUND;NOT_FOUND;1")])


NEW_GAME_VARS = pre("clear per-game variables", """
vars.put('game_over', 'false')
vars.put('last_month', '0')
""")

# Keep one seeded user per thread even though the CSV moves on each iteration.
PIN_USER = pre("pin this thread's user", """
vars.put('my_user', vars.get('username'))
vars.put('my_token', vars.get('token'))
""")

START_WAIT = pre("remember which month is closing", """
vars.put('target_month', vars.get('cur_month') ?: '1')
vars.put('waiting', 'true')
""")

POLL_CHECK = post("still simulating?", """
import groovy.json.JsonSlurper
try {
    def g = new JsonSlurper().parseText(prev.getResponseDataAsString())
    int target = (vars.get('target_month') ?: '1') as int
    int done = (g.last_result_month ?: 0) as int
    if (!g.processing && done >= target) {
        vars.put('waiting', 'false')
        vars.put('cur_month', String.valueOf(g.month))
        vars.put('last_month', String.valueOf(done))
        vars.put('game_over', g.status == 'finished' ? 'true' : 'false')
    }
} catch (Exception e) {
    log.warn('poll response was not a game: ' + e.message)
    vars.put('waiting', 'false')
    prev.setSuccessful(false)
}
""")


def wait_for_month(name: str = "wait_for_results") -> N:
    """Poll the game until the month just closed has results (the worker runs it in the background)."""
    cond = ('${__jexl3("${waiting}" == "true" && ${__jm__' + name + '__idx} < ${__P(max_polls,600)})}')
    return while_(name, cond, [
        http("GET /api/games/{gid} (poll)", "GET", "/api/games/${gid}", children=[
            expect(), POLL_CHECK, pause("${__P(poll_ms,500)}", "Poll interval")]),
    ])


def end_turn_and_wait(label: str = "Month: end turn until results are ready") -> N:
    """One transaction from end-turn to results ready, timers included, so it measures wall time."""
    return transaction(label, [
        http("POST /api/games/{gid}/end-turn", "POST", "/api/games/${gid}/end-turn", "{}",
             [START_WAIT, expect(), sla("sla_write_ms")]),
        wait_for_month(),
    ], include_timers=True)


def read_results() -> list[N]:
    return [
        http("GET /api/games/{gid}/results/{month}", "GET", "/api/games/${gid}/results/${last_month}",
             children=[expect(), sla(), json_has("$.guests")]),
        http("GET /api/games/{gid}/results/{month}/replay/{day}", "GET",
             "/api/games/${gid}/results/${last_month}/replay/${__Random(1,${__P(sim_days,30)},)}",
             children=[expect(), sla()]),
    ]


def common(extra_settings: list[tuple[str, str]] | None = None) -> list[N]:
    return [settings(extra_settings), http_defaults(), JSON_HEADERS]


# ------------------------------------------------------------------ the plans

PLANS: dict[str, str] = {}


def plan(filename: str, title: str, comment: str, children: list[N]) -> None:
    PLANS[filename] = test_plan(title, comment, children + listeners())


plan("00-seed-users.jmx", "Parkfolk 00: seed users",
     "Run this first, once per database. Registers -Jusers accounts slowly (the server allows 30 sign-ups "
     "per minute per IP) and writes data/sessions.csv (username,token). The other plans read that file, "
     "so they never log in and never hit the login limit. Sessions do not expire, so the file stays valid "
     "until the database is reset. -Jappend=true adds to the file instead of replacing it.",
     common([("users", "${__P(users,60)}"), ("user_password", "${__P(user_password,perf-pass-123)}")]) + [
         cookie_manager(),
         thread_group("Register users one at a time", "1", "1", loops="${__P(users,60)}", on_error="continue", children=[
             http("POST /api/auth/register", "POST", "/api/auth/register",
                  '{"username":"${uname}","email":"${uname}@example.test","password":"${user_password}"}', [
                      pre("pick a unique username", """
def prefix = props.getProperty('user_prefix', 'perf')
def stamp = new Date().format('MMddHHmmss')
vars.put('uname', (prefix + '_' + stamp + '_' + vars.getIteration()).take(32))
"""),
                      pause("${__P(register_gap_ms,2500)}", "Stay under the sign-up limit"),
                      expect(),
                      header_regex("token", "session=([^;]+)"),
                      post("append to data/sessions.csv", """
import org.apache.jmeter.services.FileServer
def name = props.getProperty('sessions_csv', 'data/sessions.csv')
def f = new File(name)
if (!f.isAbsolute()) f = new File(FileServer.getFileServer().getBaseDir(), name)
synchronized (FileServer.class) {
    f.parentFile.mkdirs()
    if (vars.getIteration() == 1 && props.getProperty('append', 'false') != 'true') f.delete()
    if (!f.exists()) f.text = 'username,token\\n'
    if (prev.isSuccessful() && vars.get('token') != 'NOT_FOUND') {
        f << vars.get('uname') + ',' + vars.get('token') + '\\n'
    } else {
        log.warn('sign-up failed for ' + vars.get('uname') + ': ' + prev.getResponseCode())
    }
}
"""),
                  ]),
             when("Give points? (-Jpoints > 0, test mode only)", "${__jexl3(${__P(points,0)} > 0)}", [
                 http("POST /api/test/me/points", "POST", "/api/test/me/points",
                      '{"points":${__P(points,0)}}', [expect()]),
             ]),
         ]),
     ])

plan("01-read-mix.jmx", "Parkfolk 01: lobby and reference reads",
     "Steady read traffic: health, catalog, scenarios, who-am-I, profile, the games list, one game and its park. "
     "Each thread keeps one seeded user and one solo game. Good first plan to get a baseline.",
     common() + [
         thread_group("Readers", "${__P(threads,20)}", "${__P(rampup,30)}", duration="${__P(duration,300)}", children=[
             csv_users(), session_header("my_token"), think(),
             once("Set up once per thread", [
                 http("GET /api/health (setup)", "GET", "/api/health", children=[PIN_USER, expect()]),
                 create_game(),
             ]),
             http("GET /api/health", "GET", "/api/health", children=[expect(), sla()]),
             http("GET /api/catalog", "GET", "/api/catalog", children=[expect(), sla()]),
             http("GET /api/scenarios", "GET", "/api/scenarios", children=[expect(), sla()]),
             http("GET /api/auth/me", "GET", "/api/auth/me", children=[expect(), sla(), json_has("$.username")]),
             http("GET /api/me/profile", "GET", "/api/me/profile", children=[expect(), sla()]),
             http("GET /api/games", "GET", "/api/games", children=[expect(), sla()]),
             http("GET /api/games/{gid}", "GET", "/api/games/${gid}", children=[expect(), sla(), json_has("$.players")]),
             http("GET /api/games/{gid}/park", "GET", "/api/games/${gid}/park", children=[expect(), sla(), json_has("$.objects")]),
         ]),
     ])

plan("02-lobby-growth.jmx", "Parkfolk 02: games list as players pile up games",
     "Each thread keeps one user who creates another solo game every iteration and then reads the games "
     "list a few times. Watch GET /api/games over time in the report: it shows how the list copes as each "
     "user's game count grows. The count is saved per sample if you run with -Jsample_variables=games_count.",
     common() + [
         thread_group("Hoarders", "${__P(threads,10)}", "${__P(rampup,20)}", duration="${__P(duration,600)}", children=[
             csv_users(), session_header("my_token"),
             once("Set up once per thread", [
                 http("GET /api/health (setup)", "GET", "/api/health", children=[PIN_USER, expect()]),
             ]),
             when("Below -Jmax_games_per_user?",
                  '${__groovy(vars.getIteration() <= ${__P(max_games_per_user,400)})}', [create_game()]),
             loop("Read the list", "${__P(list_reads,5)}", [
                 http("GET /api/games", "GET", "/api/games", children=[
                     expect(), sla(),
                     post("count games", """
import groovy.json.JsonSlurper
try { vars.put('games_count', String.valueOf(new JsonSlurper().parseText(prev.getResponseDataAsString()).size())) }
catch (Exception e) { vars.put('games_count', '-1') }
"""),
                 ]),
                 think(),
             ]),
         ]),
     ])

plan("03-park-editing.jmx", "Parkfolk 03: park editing",
     "Busy builders: each iteration resets the draft, builds paths and a ride, adds scenery, sets prices and staff, "
     "removes things again and reads the park back. One request is invalid on purpose and must get 422. "
     "Resetting every iteration keeps the money from running out, so the plan can run for as long as you like.",
     common() + [
         thread_group("Builders", "${__P(threads,20)}", "${__P(rampup,30)}", duration="${__P(duration,300)}", children=[
             csv_users(), session_header("my_token"), think(),
             once("Set up once per thread", [
                 http("GET /api/health (setup)", "GET", "/api/health", children=[PIN_USER, expect()]),
                 create_game(),
             ]),
             transaction("Edit session", [
                 http("POST /park/reset", "POST", "/api/games/${gid}/park/reset", "{}", [expect(), sla("sla_write_ms")]),
                 http("POST /park/actions (spine, carousel, stall)", "POST", "/api/games/${gid}/park/actions",
                      SMALL_BUILD, [expect(), sla("sla_write_ms")]),
                 http("POST /park/actions (side path, bench, staff)", "POST", "/api/games/${gid}/park/actions",
                      SIDE_BUILD, [expect(), sla("sla_write_ms"), json_extract(
                          "bench_id;ride_id", "$.objects[?(@.key=='bench')].id;$.objects[?(@.key=='carousel')].id",
                          "NOT_FOUND;NOT_FOUND")]),
                 http("POST /park/actions (prices and staff)", "POST", "/api/games/${gid}/park/actions",
                      '{"actions":[{"type":"set_price","target":"park","price":${__Random(5,25,)}},'
                      '{"type":"set_price","target":"${ride_id}","price":${__Random(1,8,)}},'
                      '{"type":"set_staff","role":"handyman","count":${__Random(1,4,)}}]}',
                      [expect(), sla("sla_write_ms")]),
                 http("POST /park/actions (remove bench and side path)", "POST", "/api/games/${gid}/park/actions",
                      '{"actions":[{"type":"remove","id":"${bench_id}"},'
                      '{"type":"remove_path","tiles":[[30,5],[31,5],[32,5]]}]}', [expect(), sla("sla_write_ms")]),
                 http("POST /park/actions (invalid: ride on a path, expect 422)", "POST",
                      "/api/games/${gid}/park/actions",
                      '{"actions":[{"type":"place","key":"carousel","x":20,"y":20}]}', [expect("422"), sla()]),
                 http("GET /park", "GET", "/api/games/${gid}/park", children=[expect(), sla(), json_has("$.objects")]),
             ]),
         ]),
     ])

plan("04-month-simulation.jmx", "Parkfolk 04: month simulation",
     "The heavy path. Each iteration starts a solo game, builds a full park in one request, then plays "
     "-Jmonths months. The transaction 'Month: end turn until results are ready' times end-turn plus polling "
     "until the worker has simulated the month, so it is the number to watch. Keep threads low at first: every "
     "thread queues a whole month of guests. Server settings such as PARKGAME_SIM_DAYS and "
     "PARKGAME_VISITOR_SCALE change the cost per month; note them with your results.",
     common([("months", "${__P(months,3)}")]) + [
         thread_group("Players", "${__P(threads,4)}", "${__P(rampup,20)}", duration="${__P(duration,900)}", children=[
             csv_users(), session_header("my_token"),
             once("Set up once per thread", [
                 http("GET /api/health (setup)", "GET", "/api/health", children=[PIN_USER, expect()]),
             ]),
             create_game(months="${months}"),
             http("POST /park/actions (full park)", "POST", "/api/games/${gid}/park/actions", BIG_BUILD,
                  [expect(), sla("sla_write_ms")]),
             loop("Play months", "${months}", [
                 end_turn_and_wait(),
                 *read_results(),
                 http("POST /park/actions (adjust staff)", "POST", "/api/games/${gid}/park/actions",
                      '{"actions":[{"type":"set_staff","role":"handyman","count":${__Random(3,6,)}}]}',
                      [expect("200|409")]),
             ]),
         ]),
     ])

plan("05-results-replay.jmx", "Parkfolk 05: results and replays",
     "Each thread first plays -Jhistory_months months of one solo game (setup, not the point of the test), then "
     "reads month results and day replays at random, the way the results screen does. Pass -Jsim_days to "
     "match the server's PARKGAME_SIM_DAYS so replay days exist.",
     common([("history_months", "${__P(history_months,3)}")]) + [
         thread_group("Viewers", "${__P(threads,20)}", "${__P(rampup,60)}", duration="${__P(duration,600)}", children=[
             csv_users(), session_header("my_token"), think(),
             once("Set up once per thread: play some months", [
                 http("GET /api/health (setup)", "GET", "/api/health", children=[PIN_USER, expect()]),
                 create_game(months="${__P(months,24)}", label="POST /api/games (setup)"),
                 http("POST /park/actions (setup: full park)", "POST", "/api/games/${gid}/park/actions",
                      BIG_BUILD, [expect()]),
                 loop("Play history", "${history_months}", [end_turn_and_wait("Setup month")]),
             ]),
             http("GET /api/games/{gid}/results/{random month}", "GET",
                  "/api/games/${gid}/results/${__Random(1,${last_month},)}",
                  children=[expect(), sla(), json_has("$.guests")]),
             http("GET /api/games/{gid}/results/{random month}/replay/{day}", "GET",
                  "/api/games/${gid}/results/${__Random(1,${last_month},)}/replay/${__Random(1,${__P(sim_days,30)},)}",
                  children=[expect(), sla()]),
             http("GET /api/games/{gid}", "GET", "/api/games/${gid}", children=[expect(), sla()]),
         ]),
     ])

plan("06-multiplayer-turns.jmx", "Parkfolk 06: multiplayer turns",
     "Two seeded users per iteration: a host creates a -Jmp_mode game (vs or coop), a guest joins with the "
     "invite code, the host starts it, both build, both end the turn (the turn closes early once everyone is "
     "done) and both read the results. Repeats for -Jmonths months per game.",
     common([("months", "${__P(months,2)}"), ("mp_mode", "${__P(mp_mode,vs)}")]) + [
         thread_group("Pairs", "${__P(threads,10)}", "${__P(rampup,30)}", duration="${__P(duration,600)}", children=[
             csv_users("host_user,host_token", "Host (next row)"),
             csv_users("guest_user,guest_token", "Guest (row after)"),
             think(),
             simple("As host: create", [
                 session_header("host_token", "Host cookie"),
                 http("POST /api/games (host creates)", "POST", "/api/games",
                      new_game_body("${mp_mode}", "${months}"), [
                          NEW_GAME_VARS, expect(), sla("sla_write_ms"),
                          json_extract("gid;invite_code;cur_month", "$.id;$.invite_code;$.month", "NOT_FOUND;NOT_FOUND;1")]),
             ]),
             simple("As guest: join", [
                 session_header("guest_token", "Guest cookie"),
                 http("POST /api/games/join", "POST", "/api/games/join", '{"invite_code":"${invite_code}"}',
                      [expect(), sla("sla_write_ms")]),
             ]),
             simple("As host: start", [
                 session_header("host_token", "Host cookie"),
                 http("POST /api/games/{gid}/start", "POST", "/api/games/${gid}/start", "{}",
                      [expect(), sla("sla_write_ms"), json_extract("cur_month", "$.month", "1")]),
             ]),
             loop("Play months", "${months}", [
                 simple("As host: build", [
                     session_header("host_token", "Host cookie"),
                     http("POST /park/actions (host)", "POST", "/api/games/${gid}/park/actions", SMALL_BUILD,
                          [expect("200|422"), sla("sla_write_ms")]),
                     http("POST /end-turn (host)", "POST", "/api/games/${gid}/end-turn", "{}",
                          [START_WAIT, expect(), sla("sla_write_ms")]),
                 ]),
                 simple("As guest: build, end turn", [
                     session_header("guest_token", "Guest cookie"),
                     http("POST /park/actions (guest)", "POST", "/api/games/${gid}/park/actions", SIDE_BUILD,
                          [expect("200|422"), sla("sla_write_ms")]),
                     http("GET /api/games/{gid} (guest)", "GET", "/api/games/${gid}", children=[expect(), sla()]),
                     transaction("Month: last player ends turn until results are ready", [
                         http("POST /end-turn (guest, closes the turn)", "POST", "/api/games/${gid}/end-turn", "{}",
                              [expect(), sla("sla_write_ms")]),
                         wait_for_month(),
                     ], include_timers=True),
                     *read_results(),
                 ]),
                 simple("As host: read results", [
                     session_header("host_token", "Host cookie"),
                     *read_results(),
                 ]),
             ]),
         ]),
     ])

plan("07-soak-history.jmx", "Parkfolk 07: soak with growing history",
     "Long run. 'Players' keep playing solo games month after month, so finished months, replays and queued "
     "work pile up. 'Lobby watchers' do the everyday reads at the same time. Compare the first and last "
     "ten minutes of the watchers' latency in the report to see how the server ages under history.",
     common([("months", "${__P(months,24)}")]) + [
         thread_group("Players", "${__P(players,6)}", "${__P(rampup,60)}", duration="${__P(duration,3600)}", children=[
             csv_users(), session_header("my_token"),
             once("Set up once per thread", [
                 http("GET /api/health (setup)", "GET", "/api/health", children=[PIN_USER, expect()]),
             ]),
             create_game(months="${months}"),
             http("POST /park/actions (full park)", "POST", "/api/games/${gid}/park/actions", BIG_BUILD,
                  [expect(), sla("sla_write_ms")]),
             loop("Play the whole game", "${months}", [
                 when("Game still running?", '${__jexl3("${game_over}" != "true")}', [
                     end_turn_and_wait(),
                     http("GET /api/games/{gid}/results/{month}", "GET", "/api/games/${gid}/results/${last_month}",
                          children=[expect(), sla()]),
                 ]),
             ]),
         ]),
         thread_group("Lobby watchers", "${__P(watchers,20)}", "${__P(rampup,60)}", duration="${__P(duration,3600)}",
                      children=[
                          csv_users(), session_header("my_token"), think(),
                          once("Set up once per thread", [
                              http("GET /api/health (setup)", "GET", "/api/health", children=[PIN_USER, expect()]),
                              create_game(),
                          ]),
                          http("GET /api/games", "GET", "/api/games", children=[expect(), sla()]),
                          http("GET /api/games/{gid}", "GET", "/api/games/${gid}", children=[expect(), sla()]),
                          http("GET /api/me/profile", "GET", "/api/me/profile", children=[expect(), sla()]),
                          http("GET /api/catalog", "GET", "/api/catalog", children=[expect(), sla()]),
                      ]),
     ])

plan("08-auth-limits.jmx", "Parkfolk 08: sign-in limits under load",
     "Checks the per-IP sign-in and sign-up limits hold up under a burst: every answer must be 200 or 429, "
     "never an error. Running this locks logins from your IP for about a minute, so do not run it at the "
     "same time as another plan, and run 00-seed-users first (it needs data/sessions.csv for usernames).",
     common([("user_password", "${__P(user_password,perf-pass-123)}")]) + [
         thread_group("Login burst", "${__P(threads,10)}", "1", duration="${__P(duration,120)}", children=[
             csv_users(),
             http("POST /api/auth/login", "POST", "/api/auth/login",
                  '{"username":"${username}","password":"${user_password}"}', [expect("200|429"), sla()]),
             http("GET /api/auth/me (seeded session)", "GET", "/api/auth/me", children=[
                 session_header("token"), expect(), sla()]),
             pause("${__P(burst_gap_ms,200)}"),
         ]),
         thread_group("Sign-up burst", "${__P(signup_threads,3)}", "1", duration="${__P(duration,120)}", children=[
             http("POST /api/auth/register", "POST", "/api/auth/register",
                  '{"username":"burst_${__threadNum}_${__time(HHmmssSSS,)}","email":"burst@example.test",'
                  '"password":"${user_password}"}', [expect("200|429"), sla()]),
             pause("${__P(burst_gap_ms,200)}"),
         ]),
     ])


def main() -> None:
    for name, xml in PLANS.items():
        (OUT / name).write_text(xml)
        print("wrote", OUT / name)


if __name__ == "__main__":
    main()
