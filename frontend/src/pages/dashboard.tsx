import { useState } from "react";
import { useLocation } from "wouter";
import { SidebarLayout } from "@/components/layout";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Brain,
  Users,
  Calendar,
  Lightbulb,
  Search,
  ArrowRight,
  Clock,
  MessageSquare,
} from "lucide-react";
import { Link } from "wouter";
import { PromptQueue } from "@/components/prompts";
import { DataHealthCard } from "@/components/dashboard/DataHealthCard";
import { useMemoryStats, useRecentConversations } from "@/hooks/use-dashboard";
import { useSources } from "@/hooks/use-continuum";
import { formatDistanceToNow } from "date-fns";

function StatCard({
  title,
  value,
  isLoading,
  icon: Icon,
  description,
}: {
  title: string;
  value: number;
  isLoading?: boolean;
  icon: React.ElementType;
  description: string;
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
        {isLoading ? (
          <Skeleton className="h-8 w-16 mb-1" />
        ) : (
          <div className="text-2xl font-bold">{value.toLocaleString()}</div>
        )}
        <p className="text-xs text-muted-foreground mt-1">{description}</p>
      </CardContent>
    </Card>
  );
}

export default function DashboardPage() {
  const [quickQuery, setQuickQuery] = useState("");
  const [, setLocation] = useLocation();

  const { data: stats, isLoading: statsLoading } = useMemoryStats();
  const { data: sources, isLoading: sourcesLoading } = useSources();
  const { data: conversations, isLoading: convsLoading } = useRecentConversations(4);

  function handleQuickQuery(e: React.FormEvent) {
    e.preventDefault();
    if (!quickQuery.trim()) return;
    setLocation("/chat?q=" + encodeURIComponent(quickQuery.trim()));
    setQuickQuery("");
  }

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

        {/* Data Health */}
        <DataHealthCard />

        {/* Memory Stats Grid */}
        <div>
          <h2 className="text-lg font-semibold mb-4">Memory Overview</h2>
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
            <StatCard
              title="People"
              value={stats?.peopleCount ?? 0}
              isLoading={statsLoading}
              icon={Users}
              description="Contacts & relationships"
            />
            <StatCard
              title="Events"
              value={stats?.episodeCount ?? 0}
              isLoading={statsLoading}
              icon={Calendar}
              description="Meetings & activities"
            />
            <StatCard
              title="Knowledge"
              value={stats?.knowledgeCount ?? 0}
              isLoading={statsLoading}
              icon={Lightbulb}
              description="Facts & insights"
            />
            <StatCard
              title="Sources"
              value={sources?.length ?? 0}
              isLoading={sourcesLoading}
              icon={Brain}
              description="Connected integrations"
            />
          </div>
        </div>

        {/* Recent Queries */}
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
            {convsLoading ? (
              Array.from({ length: 3 }).map((_, i) => (
                <Card key={i}>
                  <CardContent className="p-4">
                    <div className="flex items-start gap-3">
                      <Skeleton className="w-8 h-8 rounded-lg shrink-0" />
                      <div className="flex-1 space-y-2">
                        <Skeleton className="h-4 w-3/4" />
                        <Skeleton className="h-3 w-1/3" />
                      </div>
                    </div>
                  </CardContent>
                </Card>
              ))
            ) : conversations && conversations.length > 0 ? (
              conversations.map((conv) => (
                <Link key={conv.id} href={`/chat?conversation=${conv.id}`}>
                  <Card className="hover:border-primary/30 transition-colors cursor-pointer group">
                    <CardContent className="p-4">
                      <div className="flex items-start gap-3">
                        <div className="w-8 h-8 rounded-lg bg-primary/10 flex items-center justify-center shrink-0 group-hover:bg-primary/20 transition-colors">
                          <MessageSquare className="w-4 h-4 text-primary" />
                        </div>
                        <div className="flex-1 min-w-0">
                          <div className="flex items-center justify-between gap-2">
                            <p className="font-medium text-sm truncate">
                              {conv.title || "Untitled conversation"}
                            </p>
                            <span className="text-[10px] text-muted-foreground whitespace-nowrap flex items-center gap-1">
                              <Clock className="w-3 h-3" />
                              {formatDistanceToNow(new Date(conv.createdAt), {
                                addSuffix: true,
                              })}
                            </span>
                          </div>
                        </div>
                      </div>
                    </CardContent>
                  </Card>
                </Link>
              ))
            ) : (
              <p className="text-sm text-muted-foreground text-center py-4">
                No conversations yet. Try asking a question above!
              </p>
            )}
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
                    <Search className="w-5 h-5 text-green-500" />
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
