export default function StatusDot({ status }: { status: string }) {
  const colors: Record<string, string> = {
    green: "bg-green-500",
    amber: "bg-amber-500",
    red: "bg-red-500",
  };

  return (
    <span
      className={`inline-block w-3 h-3 rounded-full ${colors[status] || "bg-gray-300"}`}
      title={`Margin: ${status}`}
    />
  );
}
