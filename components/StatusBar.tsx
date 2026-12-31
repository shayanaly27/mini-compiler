export default function StatusBar({ errors, ready, tab }: { errors: number; ready: boolean; tab: string }) {
  return (
    <div className="flex gap-4 bg-[#007ACC] px-3 py-0.5 text-white">
      <span>Errors: {errors}</span>
      <span className="mr-auto">{tab}</span>
      <span>{ready ? "Python ready" : "Loading Python..."}</span>
    </div>
  );
}