"""One short-lived QuickJS guest. Only stdin and stdout are used by the Python host."""
import json
import sys


# Capture serialization and the supplied arguments outside the generated function.
# The guest is a plain JS context without any Python callbacks, module loader or OS APIs.
BOOT = r"""
(body, data) => {
  "use strict";
  const stringify = JSON.stringify.bind(JSON);
  const fn = new Function("words", "tags", "sizes", '"use strict";\n' + body);
  const batch = JSON.parse(data);
  const out = [];
  Math.random = undefined;
  globalThis.Date = undefined;
  globalThis.eval = undefined;
  globalThis.Function = undefined;
  for (const [words,tags,sizes=[]] of batch) {
    const v = fn(Object.freeze(words), Object.freeze(tags), Object.freeze(sizes));
    if (v !== null && !Array.isArray(v) && !Number.isFinite(v)) throw Error();
    out.push(v);
  }
  return stringify(out);
}
"""


def main():
    import quickjs
    payload = json.loads(sys.stdin.buffer.read(16_000_001))
    vm = quickjs.Context()
    vm.set_memory_limit(96 * 1024 * 1024)
    vm.set_max_stack_size(512 * 1024)
    vm.set_time_limit(4)
    run = vm.eval(BOOT)
    data = json.dumps(payload["rows"], ensure_ascii=False)
    answer = run(payload["body"], data)
    if not isinstance(answer, str) or len(answer) > 4_000_000:
        raise ValueError()
    sys.stdout.buffer.write(answer.encode("utf-8"))


if __name__ == "__main__":
    try:
        main()
    except ImportError:
        sys.exit(3)
    except Exception:
        # Never expose guest error strings, stack frames or corpus text.
        sys.exit(2)
