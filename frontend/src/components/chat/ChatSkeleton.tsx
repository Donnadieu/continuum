import { Skeleton } from "@/components/ui/skeleton";

export function ChatSkeleton() {
  return (
    <div className="flex flex-col h-full max-w-3xl mx-auto w-full">
      <div className="flex-1 overflow-y-auto p-4 md:p-6 space-y-8">
        {/* Welcome message skeleton */}
        <div className="flex gap-4">
          <Skeleton className="w-8 h-8 rounded-lg" />
          <div className="flex-1 max-w-[80%]">
            <Skeleton className="h-24 rounded-2xl" />
          </div>
        </div>

        {/* User message skeleton */}
        <div className="flex gap-4 flex-row-reverse">
          <Skeleton className="w-8 h-8 rounded-full" />
          <div className="flex-1 max-w-[80%] flex justify-end">
            <Skeleton className="h-16 w-64 rounded-2xl" />
          </div>
        </div>

        {/* Assistant response skeleton */}
        <div className="flex gap-4">
          <Skeleton className="w-8 h-8 rounded-lg" />
          <div className="flex-1 max-w-[80%]">
            <Skeleton className="h-32 rounded-2xl" />
          </div>
        </div>
      </div>

      {/* Input area skeleton */}
      <div className="p-4 md:p-6 border-t border-border/50">
        <Skeleton className="h-[66px] rounded-xl" />
      </div>
    </div>
  );
}
