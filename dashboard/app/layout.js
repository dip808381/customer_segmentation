import "./globals.css";

export const metadata = {
  title: "Customer Segmentation Intelligence",
  description: "End-to-end customer segmentation pipeline dashboard with interactive analytics",
};

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
