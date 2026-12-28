import { Schibsted_Grotesk } from "next/font/google";
import Link from "next/link";
import "./globals.css";

const font = Schibsted_Grotesk({ subsets: ["latin", "latin-ext"], variable: "--font" });

export const metadata = {
  title: "Safe Agent Gateway",
  description: "A security guard for AI agents. It checks each action before it happens, then allows it, asks a human, or blocks it.",
};

export default function Layout({ children }) {
  return (
    <html lang="en" className={font.variable}>
      <body>
        <header className="nav">
          <Link href="/" className="brand">Safe Agent Gateway</Link>
          <nav>
            <Link href="/#how">How it works</Link>
            <Link href="/#features">Features</Link>
            <Link href="/#results">Test results</Link>
            <Link href="/attacks">Attack simulator</Link>
          </nav>
          <Link href="/demo" className="button primary">Try the demo</Link>
        </header>
        {children}
        <footer>
          <span>A portfolio project by Nihal. All tools here are for practice.</span>
          <span>
            <a href="https://github.com/nihallll130/safe-agent-gateway">Code on GitHub</a>
            <Link href="/dashboard">Reviewer sign in</Link>
          </span>
        </footer>
      </body>
    </html>
  );
}
