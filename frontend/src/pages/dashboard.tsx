import { useState } from "react";
import { SidebarLayout } from "@/components/layout";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  Brain,
  Users,
  Calendar,
  Lightbulb,
  Search,
  ArrowRight,
  Clock,
  TrendingUp,
  MessageSquare
} from "lucide-react";
import { Link } from "wouter";
import { PromptQueue } from "@/components/prompts";

// TODO: Replace MEMORY_STATS with real API call to /api/v1/stats or /api/v1/memory/stats
// Should fetch actual counts of entities, events, knowledge items, and connected sources
const MEMORY_STATS = {
  people: 47,
  events: 128,
  knowledge: 312,
  sources: 5
};

// TODO: Replace RECENT_PROMPTS with real API call to /api/v1/conversations?limit=4
// Should fetch recent conversation history with query and response previews
const RECENT_PROMPTS = [
  {
    id: "1",
    query: "What projects am I working on?",
    timestamp: "2 hours ago",
    responsePreview: "You're currently working on three main projects: Continuum AI Platform, Q4 Marketing..."
  },
  {
    id: "2",
    query: "Who is Sarah Chen?",
    timestamp: "Yesterday",
    responsePreview: "Sarah Chen is your colleague at Acme Corp. She works in the Engineering department and..."
  },
  {
    id: "3",
    query: "When is my next meeting with the design team?",
    timestamp: "2 days ago",
    responsePreview: "Your next meeting with the design team is scheduled for Thursday at 2:00 PM..."
  },
  {
    id: "4",
    query: "What did I discuss with Mike last week?",
    timestamp: "3 days ago",
    responsePreview: "Last week, you and Mike discussed the Q4 roadmap and the upcoming product launch timeline..."
  }
];

// Memory stat card component
function StatCard({
  title,
  value,
  icon: Icon,
  description,
  trend
}: {
  title: string;
  value: number;
  icon: React.ElementType;
  description: string;
  trend?: string;
}) {
  return (
    <Card className="hover:border-primary/30 transition-colors">
      <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
        <CardTitle className="text-sm font-medium text-muted-foreground">
          {title}
        </CardTitle>
        <Icon className="h-4 w-4 text-muted-foreground" />
      </CardHeader>
      <CardContent>
        <div className="text-2xl font-bold">{value.toLocaleString()}</div>
        <div className="flex items-center justify-between mt-1">
          <p className="text-xs text-muted-foreground">{description}</p>
          {trend && (
            <Badge variant="secondary" className="text-[10px] gap-1">
              <TrendingUp className="w-3 h-3" />
              {trend}
            </Badge>
          )}
        </div>
      </CardContent>
    </Card>
  );
}

export default function DashboardPage() {
  const [quickQuery, setQuickQuery] = useState("");

  const handleQuickQuery = (e: React.FormEvent) => {
    e.preventDefault();
    if (!quickQuery.trim()) return;
    // In production, this would navigate to chat with the query
    console.log("Quick query:", quickQuery);
    setQuickQuery("");
  };

  return (
    <SidebarLayout>
      <div className="flex flex-col h-full max-w-5xl mx-auto w-full p-4 md:p-8 space-y-8 overflow-y-auto">

        {/* Header */}
        <div>
          <h1 className="text-2xl font-bold flex items-center gap-2">
            <Brain className="w-6 h-6 text-primary" />
            Dashboard
          </h1>
          <p className="text-muted-foreground text-sm mt-1">
            Your personal knowledge at a glance
          </p>
        </div>

        {/* Quick Query */}
        <Card className="bg-gradient-to-r from-primary/5 to-primary/10 border-primary/20">
          <CardHeader>
            <CardTitle className="text-lg">Ask Anything</CardTitle>
            <CardDescription>
              Query your personal knowledge base instantly
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleQuickQuery} className="flex gap-2">
              <div className="relative flex-1">
                <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
                <Input
                  placeholder="e.g., Who did I meet last week? What are my upcoming deadlines?"
                  value={quickQuery}
                  onChange={(e) => setQuickQuery(e.target.value)}
                  className="pl-9 bg-background"
                />
              </div>
              <Button type="submit" disabled={!quickQuery.trim()}>
                <ArrowRight className="w-4 h-4" />
              </Button>
            </form>
          </CardContent>
        </Card>

        {/* Progressive Capture Prompts */}
        <PromptQueue maxDisplay={3} defaultCollapsed={false} />

        {/* Memory Stats Grid */}
        <div>
          <h2 className="text-lg font-semibold mb-4">Memory Overview</h2>
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
            <StatCard
              title="People"
              value={MEMORY_STATS.people}
              icon={Users}
              description="Contacts & relationships"
              trend="+5 this week"
            />
            <StatCard
              title="Events"
              value={MEMORY_STATS.events}
              icon={Calendar}
              description="Meetings & activities"
              trend="+12 this week"
            />
            <StatCard
              title="Knowledge"
              value={MEMORY_STATS.knowledge}
              icon={Lightbulb}
              description="Facts & insights"
              trend="+28 this week"
            />
            <StatCard
              title="Sources"
              value={MEMORY_STATS.sources}
              icon={Brain}
              description="Connected integrations"
            />
          </div>
        </div>

        {/* Recent Prompts */}
        <div>
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-lg font-semibold">Recent Queries</h2>
            <Link href="/chat">
              <Button variant="ghost" size="sm" className="gap-1 text-xs">
                View All
                <ArrowRight className="w-3 h-3" />
              </Button>
            </Link>
          </div>
          <div className="space-y-3">
            {RECENT_PROMPTS.map((prompt) => (
              <Card
                key={prompt.id}
                className="hover:border-primary/30 transition-colors cursor-pointer group"
              >
                <CardContent className="p-4">
                  <div className="flex items-start gap-3">
                    <div className="w-8 h-8 rounded-lg bg-primary/10 flex items-center justify-center shrink-0 group-hover:bg-primary/20 transition-colors">
                      <MessageSquare className="w-4 h-4 text-primary" />
                    </div>
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center justify-between gap-2 mb-1">
                        <p className="font-medium text-sm truncate">{prompt.query}</p>
                        <span className="text-[10px] text-muted-foreground whitespace-nowrap flex items-center gap-1">
                          <Clock className="w-3 h-3" />
                          {prompt.timestamp}
                        </span>
                      </div>
                      <p className="text-xs text-muted-foreground line-clamp-1">
                        {prompt.responsePreview}
                      </p>
                    </div>
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
        </div>

        {/* Quick Actions */}
        <div>
          <h2 className="text-lg font-semibold mb-4">Quick Actions</h2>
          <div className="grid gap-3 md:grid-cols-3">
            <Link href="/chat">
              <Card className="hover:border-primary/30 transition-colors cursor-pointer h-full">
                <CardContent className="p-4 flex items-center gap-3">
                  <div className="w-10 h-10 rounded-lg bg-blue-500/10 flex items-center justify-center">
                    <MessageSquare className="w-5 h-5 text-blue-500" />
                  </div>
                  <div>
                    <p className="font-medium text-sm">Start Chat</p>
                    <p className="text-xs text-muted-foreground">Ask your AI assistant</p>
                  </div>
                </CardContent>
              </Card>
            </Link>
            <Link href="/memory">
              <Card className="hover:border-primary/30 transition-colors cursor-pointer h-full">
                <CardContent className="p-4 flex items-center gap-3">
                  <div className="w-10 h-10 rounded-lg bg-purple-500/10 flex items-center justify-center">
                    <Brain className="w-5 h-5 text-purple-500" />
                  </div>
                  <div>
                    <p className="font-medium text-sm">Browse Memory</p>
                    <p className="text-xs text-muted-foreground">View extracted facts</p>
                  </div>
                </CardContent>
              </Card>
            </Link>
            <Link href="/sources">
              <Card className="hover:border-primary/30 transition-colors cursor-pointer h-full">
                <CardContent className="p-4 flex items-center gap-3">
                  <div className="w-10 h-10 rounded-lg bg-green-500/10 flex items-center justify-center">
                    <TrendingUp className="w-5 h-5 text-green-500" />
                  </div>
                  <div>
                    <p className="font-medium text-sm">Add Sources</p>
                    <p className="text-xs text-muted-foreground">Connect more data</p>
                  </div>
                </CardContent>
              </Card>
            </Link>
          </div>
        </div>
      </div>
    </SidebarLayout>
  );
}
