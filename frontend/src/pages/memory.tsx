import { SidebarLayout } from "@/components/layout";
import { useMemoryStats } from "@/hooks/use-memory";
import { EpisodeList } from "@/components/memory/EpisodeList";
import { KnowledgeList } from "@/components/memory/KnowledgeList";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Card, CardContent } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { Brain, Users, CalendarDays, GitFork, Lightbulb, ArrowRight } from "lucide-react";
import { Link } from "wouter";
import { Button } from "@/components/ui/button";

function StatCard({
  label,
  value,
  icon: Icon,
  isLoading,
}: {
  label: string;
  value: number | undefined;
  icon: React.ComponentType<{ className?: string }>;
  isLoading: boolean;
}) {
  return (
    <Card>
      <CardContent className="flex items-center gap-3 p-4">
        <div className="rounded-lg bg-primary/10 p-2">
          <Icon className="h-4 w-4 text-primary" />
        </div>
        <div>
          {isLoading ? (
            <Skeleton className="h-6 w-12" />
          ) : (
            <p className="text-xl font-bold">{value ?? 0}</p>
          )}
          <p className="text-xs text-muted-foreground">{label}</p>
        </div>
      </CardContent>
    </Card>
  );
}

export default function MemoryPage() {
  const { data: stats, isLoading: statsLoading } = useMemoryStats();

  return (
    <SidebarLayout>
      <div className="flex flex-col h-full max-w-5xl mx-auto w-full p-4 md:p-8 space-y-6 overflow-y-auto">
        {/* Header */}
        <div>
          <h1 className="text-2xl font-bold flex items-center gap-2">
            <Brain className="w-6 h-6 text-primary" />
            Knowledge Browser
          </h1>
          <p className="text-muted-foreground text-sm mt-1">
            Browse and explore everything Continuum knows about you.
          </p>
        </div>

        {/* Stats bar */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          <StatCard
            label="People"
            value={stats?.peopleCount}
            icon={Users}
            isLoading={statsLoading}
          />
          <StatCard
            label="Episodes"
            value={stats?.episodeCount}
            icon={CalendarDays}
            isLoading={statsLoading}
          />
          <StatCard
            label="Relationships"
            value={stats?.relationshipCount}
            icon={GitFork}
            isLoading={statsLoading}
          />
          <StatCard
            label="Knowledge"
            value={stats?.knowledgeCount}
            icon={Lightbulb}
            isLoading={statsLoading}
          />
        </div>

        {/* Tabs */}
        <Tabs defaultValue="episodes" className="flex-1">
          <TabsList>
            <TabsTrigger value="episodes">Episodes</TabsTrigger>
            <TabsTrigger value="people">People</TabsTrigger>
            <TabsTrigger value="knowledge">Knowledge</TabsTrigger>
          </TabsList>

          <TabsContent value="episodes">
            <EpisodeList />
          </TabsContent>

          <TabsContent value="people">
            <Card>
              <CardContent className="flex flex-col items-center justify-center py-12 text-center">
                <Users className="h-12 w-12 mb-4 text-muted-foreground/20" />
                <p className="text-sm text-muted-foreground mb-4">
                  View all people in the People page for detailed profiles,
                  relationships, and interaction history.
                </p>
                <Link href="/people">
                  <Button variant="outline" className="gap-2">
                    View all people
                    <ArrowRight className="h-4 w-4" />
                  </Button>
                </Link>
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="knowledge">
            <KnowledgeList />
          </TabsContent>
        </Tabs>
      </div>
    </SidebarLayout>
  );
}
