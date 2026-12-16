import { resolve } from "node:path";
import { defineConfig } from "vite";

// The design system ships React 18 as UMD globals (public/design/lib) and its
// components on window.Obs. Our code shares that one React: "react" resolves
// to a shim that re-exports window.React, and JSX compiles to React.createElement.
export default defineConfig({
  root: "ui",
  base: "./",
  resolve: {
    alias: { react: resolve(__dirname, "ui/src/react-shim.ts") },
  },
  esbuild: {
    jsx: "transform",
    jsxFactory: "React.createElement",
    jsxFragment: "React.Fragment",
    jsxInject: `import React from "react"`,
  },
  build: {
    outDir: "../dist",
    emptyOutDir: true,
    target: "es2022",
    chunkSizeWarningLimit: 1500,
    rollupOptions: {
      input: {
        popover: resolve(__dirname, "ui/popover.html"),
        settings: resolve(__dirname, "ui/settings.html"),
        overlay: resolve(__dirname, "ui/overlay.html"),
      },
    },
  },
  server: { port: 5173, strictPort: true },
  clearScreen: false,
});
