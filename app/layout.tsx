import type { Metadata } from "next";
import "./styles.css";

export const metadata: Metadata = {
  title: { default: "INTENT | Search release intelligence", template: "%s | INTENT" },
  description: "Compare ranking engines with judged shopping queries before changing what customers see.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return <html lang="en"><body><a className="skip" href="#main">Skip to content</a>{children}</body></html>;
}
