import "../app.css";
import { mount, ToastProvider } from "../obs";
import { applyTheme } from "../theme";
import { Settings } from "./Settings";

applyTheme();
mount(
  <ToastProvider>
    <Settings />
  </ToastProvider>,
);
