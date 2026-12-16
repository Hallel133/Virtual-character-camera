import "../app.css";
import { mount, ToastProvider } from "../obs";
import { applyTheme } from "../theme";
import { Popover } from "./Popover";

applyTheme();
mount(
  <ToastProvider>
    <Popover />
  </ToastProvider>,
);
