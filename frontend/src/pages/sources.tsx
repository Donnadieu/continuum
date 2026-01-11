/**
 * Data Sources page - displays all available and coming-soon data sources organized by category.
 */

import { SidebarLayout } from "@/components/layout";
import { useSources } from "@/hooks/use-continuum";
import { Database } from "lucide-react";
import {
  SourceCard,
  SourceCategorySection,
} from "@/components/sources";
import {
  SOURCE_CATEGORIES,
  getSourcesByCategory,
  type SourceCategory,
  type SourceConfig,
} from "@/config/sources";
import type { DataSource } from "@/types";

/**
 * Order of category sections to display.
 */
const CATEGORY_ORDER: SourceCategory[] = [
  "communication",
  "productivity",
  "social_professional",
  "health_fitness",
  "media",
  "manual",
];

/**
 * Find a connected data source matching the source config's sourceType.
 */
function findConnectedSource(
  sourceConfig: SourceConfig,
  connectedSources: DataSource[] | undefined
): DataSource | undefined {
  if (!connectedSources) return undefined;
  return connectedSources.find(
    (ds) => ds.sourceType === sourceConfig.sourceType
  );
}

export default function SourcesPage() {
  const { data: connectedSources, isLoading } = useSources();
  const sourcesByCategory = getSourcesByCategory();

  // Placeholder callbacks - will be wired up in later stories (US-010, US-011, US-012)
  const handleConnect = (source: SourceConfig) => {
    // TODO: Open appropriate modal based on source type
    console.log("Connect clicked:", source.id);
  };

  const handleDisconnect = (source: SourceConfig, dataSource: DataSource) => {
    // TODO: Implement disconnect confirmation and API call
    console.log("Disconnect clicked:", source.id, dataSource.id);
  };

  return (
    <SidebarLayout>
      <div className="flex flex-col h-full max-w-5xl mx-auto w-full p-4 md:p-8 space-y-8 overflow-y-auto">
        {/* Hero Section */}
        <div>
          <h1 className="text-2xl font-bold flex items-center gap-2">
            <Database className="w-6 h-6 text-primary" />
            Data Sources
          </h1>
          <p className="text-muted-foreground mt-1">
            Connect your digital life to feed Continuum's memory. Available
            sources can be connected now; others are coming soon.
          </p>
        </div>

        {/* Loading State */}
        {isLoading && (
          <div className="text-center text-muted-foreground py-8">
            Loading sources...
          </div>
        )}

        {/* Category Sections */}
        {!isLoading &&
          CATEGORY_ORDER.map((categoryKey) => {
            const sources = sourcesByCategory[categoryKey];
            const categoryInfo = SOURCE_CATEGORIES[categoryKey];

            // Skip empty categories
            if (sources.length === 0) return null;

            return (
              <SourceCategorySection
                key={categoryKey}
                category={categoryInfo}
              >
                {sources.map((source) => (
                  <SourceCard
                    key={source.id}
                    source={source}
                    connectedSource={findConnectedSource(
                      source,
                      connectedSources
                    )}
                    onConnect={handleConnect}
                    onDisconnect={handleDisconnect}
                  />
                ))}
              </SourceCategorySection>
            );
          })}
      </div>
    </SidebarLayout>
  );
}
