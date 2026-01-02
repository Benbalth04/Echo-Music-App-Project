import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, LabelList } from "recharts";
import { LeaderboardEntry } from "../scripts/sessionUtils";

export default function LeaderboardChart({ data }: { data: LeaderboardEntry[] }) {
  // Sort data by descending vote count
  const chartData = [...data].sort((a, b) => b.votes - a.votes);

  // Return the chart of artists vote data
  return (
    <div style={{ width: '100%', height: '400px', minHeight: '300px' }}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart layout="vertical" data={chartData}>
          <XAxis type="number" hide />
          <YAxis type="category" dataKey="artist" />
          <Tooltip />
          <Bar dataKey="votes" fill="#7f5af0">
            <LabelList dataKey="votes" position="right" />
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
