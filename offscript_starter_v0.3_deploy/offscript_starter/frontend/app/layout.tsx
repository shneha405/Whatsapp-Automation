import type { ReactNode } from "react";

export const metadata = { title: "OFFSCRIPT Admin", description: "Rental and booking management" };

export default function RootLayout({ children }: { children: ReactNode }) {
  return <html lang="en"><body style={{fontFamily:"Arial, sans-serif", margin:0, background:"#f6f7f9"}}>{children}</body></html>;
}
