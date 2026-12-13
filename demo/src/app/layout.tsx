import type { Metadata, Viewport } from "next";
import "./demo.css";

export const metadata: Metadata = { title: "Neora – Demo", description: "Voice triage (mSTaRT), running locally" };
export const viewport: Viewport = { width: "device-width", initialScale: 1 };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body style={{ margin: 0 }}>{children}</body>
    </html>
  );
}
