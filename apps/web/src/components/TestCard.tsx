import React from "react";
import Link from "next/link";
import { Card, CardHeader, CardTitle, CardDescription, CardFooter } from "./Card";
import Button from "./Button";
import Badge from "./Badge";

export interface TestCardProps {
  name: string;
  date?: string;
  questionCount?: number;
  durationMinutes?: number;
  href?: string;
  badgeLabel?: string;
  className?: string;
}

export const TestCard: React.FC<TestCardProps> = ({
  name,
  date,
  questionCount,
  durationMinutes,
  href = "#",
  badgeLabel = "Upcoming",
  className = "",
}) => (
  <Card className={className}>
    <CardHeader>
      <div className="flex items-center justify-between">
        <Badge tone="rank">{badgeLabel}</Badge>
        {date && <span className="text-[11px] font-mono text-ink-60">{date}</span>}
      </div>
      <CardTitle as="h3" className="text-base mt-2">
        {name}
      </CardTitle>
      {(questionCount || durationMinutes) && (
        <CardDescription>
          {questionCount ? `${questionCount} questions` : ""}
          {questionCount && durationMinutes ? " · " : ""}
          {durationMinutes ? `${durationMinutes} min` : ""}
        </CardDescription>
      )}
    </CardHeader>
    <CardFooter>
      <Link href={href} className="w-full">
        <Button variant="secondary" size="sm" className="w-full">
          View Details →
        </Button>
      </Link>
    </CardFooter>
  </Card>
);

export default TestCard;
