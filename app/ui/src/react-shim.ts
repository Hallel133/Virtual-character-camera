// "react" for our code: the React 18 instance loaded by the design system
// (public/design/lib/react.production.min.js), so our components and the
// design system's components share hooks and context.
//
// Resolved lazily: the bundler may place this module in a chunk that the
// overlay page (which has no React) also loads, so nothing may touch
// window.React until a component actually runs.
import type * as ReactTypes from "react";

type R = typeof ReactTypes;
const r = (): R => (window as unknown as { React: R }).React;

const ReactProxy = new Proxy({} as R, { get: (_t, key) => r()[key as keyof R] });
export default ReactProxy;

export const createElement: R["createElement"] = ((...a: unknown[]) => (r().createElement as (...x: unknown[]) => unknown)(...a)) as R["createElement"];
export const useCallback: R["useCallback"] = (...a) => r().useCallback(...a);
export const useEffect: R["useEffect"] = (...a) => r().useEffect(...a);
export const useLayoutEffect: R["useLayoutEffect"] = (...a) => r().useLayoutEffect(...a);
export const useMemo: R["useMemo"] = (...a) => r().useMemo(...a);
export const useRef = ((...a: unknown[]) => (r().useRef as (...x: unknown[]) => unknown)(...a)) as R["useRef"];
export const useState = ((...a: unknown[]) => (r().useState as (...x: unknown[]) => unknown)(...a)) as R["useState"];
export const useSyncExternalStore: R["useSyncExternalStore"] = (...a) => r().useSyncExternalStore(...a);
export const useId: R["useId"] = () => r().useId();
