// Typed access to the design system's components (window.Obs). The types are
// the design system's own index.d.ts, copied unchanged to obs.d.ts.
import type * as Obs from "./obs.d";

declare global {
  interface Window {
    Obs: typeof Obs;
    ReactDOM: { createRoot(el: Element): { render(node: unknown): void } };
  }
}

export const {
  Alert,
  AsyncView,
  Badge,
  Button,
  Card,
  Checkbox,
  Dialog,
  EmptyState,
  ErrorBoundary,
  ErrorState,
  NavBar,
  SelectField,
  Skeleton,
  Spinner,
  Switch,
  Tabs,
  TextField,
  ToastProvider,
  useToast,
} = window.Obs;

export function mount(node: unknown): void {
  const root = window.ReactDOM.createRoot(document.getElementById("root")!);
  root.render(node);
}
