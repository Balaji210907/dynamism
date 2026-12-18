import type { Metadata } from "next";

import { AppShell } from "@/components/app-shell";
import { AskDynamismProvider } from "@/components/assistant/ask-dynamism";
import { ToastProvider } from "@/components/toast";

import "./globals.css";

export const metadata: Metadata = {
  title: "DYNAMISM — AI Transformation Workspace",
  description:
    "Local-first AI content transformation and intelligence platform. Evidence-controlled, privacy-first, with local inference only.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" data-theme="light" suppressHydrationWarning>
      <body>
        <ToastProvider>
          <AskDynamismProvider>
            <AppShell>{children}</AppShell>
          </AskDynamismProvider>
        </ToastProvider>
      </body>
    </html>
  );
}
