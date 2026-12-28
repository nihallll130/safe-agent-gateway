import "./globals.css";

export const metadata = { title: "Safe Agent Gateway" };

export default function Layout({ children }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
