"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const links = [
  { href: "/", label: "Overview" },
  { href: "/quality", label: "Data Quality" },
  { href: "/compare", label: "Compare Sites" },
];

export default function Nav() {
  const path = usePathname();

  return (
    <nav className="bg-white border-b px-6 py-3 flex gap-6">
      <span className="font-bold text-lg mr-4">Margin Dashboard</span>
      {links.map((link) => (
        <Link
          key={link.href}
          href={link.href}
          className={`text-sm py-1 px-2 rounded ${
            path === link.href
              ? "bg-blue-100 text-blue-700 font-medium"
              : "text-gray-600 hover:text-gray-900"
          }`}
        >
          {link.label}
        </Link>
      ))}
    </nav>
  );
}
