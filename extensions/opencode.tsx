import { Plugin } from "@opencode/plugin/tui";
import { createSignal, onCleanup } from "solid-js";
import { isAbsolute } from "node:path";
import { getStatus, formatStatus } from "./status.js";

export default Plugin.define({
  id: "badwater-coding.indicator",
  setup(context) {
    return context.ui.slot({
      append: "prompt.footer.status",
      render() {
        const read = () => {
          const location = context.location ?? context.data.location.default();
          const dir = location?.directory;
          return dir && isAbsolute(dir) ? formatStatus(getStatus(dir)) : "";
        };
        const [label, setLabel] = createSignal(read());
        const timer = setInterval(() => setLabel(read()), 5000);
        onCleanup(() => clearInterval(timer));
        return <text>{label()}</text>;
      }
    });
  }
});
