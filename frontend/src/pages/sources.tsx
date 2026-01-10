import { SidebarLayout } from "@/components/layout";
import { useSources, useIngestSource } from "@/hooks/use-continuum";
import { 
  Dialog, 
  DialogContent, 
  DialogHeader, 
  DialogTitle, 
  DialogTrigger 
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Database, Plus, Mail, Calendar, FileText, Loader2, Link as LinkIcon, CheckCircle2 } from "lucide-react";
import { useState } from "react";
import { format } from "date-fns";
import { toast } from "@/hooks/use-toast";

export default function SourcesPage() {
  const { data: sources, isLoading } = useSources();
  const ingest = useIngestSource();
  const [isOpen, setIsOpen] = useState(false);
  
  // Form State
  const [noteText, setNoteText] = useState("");
  const [inputType, setInputType] = useState<"note" | "email" | "linkedin">("note");

  const handleIngest = async () => {
    if (!noteText.trim()) return;
    
    try {
      await ingest.mutateAsync({
        text: noteText,
        type: inputType,
        metadata: { title: "Manual Entry" }
      });
      toast({
        title: "Source Ingested",
        description: "Continuum is now extracting facts from this source.",
      });
      setIsOpen(false);
      setNoteText("");
    } catch (e) {
      toast({
        variant: "destructive",
        title: "Ingestion Failed",
        description: "Could not process this source. Please try again.",
      });
    }
  };

  const simulateIntegration = async (type: "email" | "calendar") => {
    try {
      await ingest.mutateAsync({
        text: type === "email" 
          ? "Subject: Project Alpha Update\nFrom: Sarah Jones\nDate: Today\n\nHi team, just wanted to confirm that the Alpha launch is delayed by 2 weeks due to the API migration. Let's meet on Monday." 
          : "Event: Q3 Planning\nAttendees: Marketing Team, Dev Team\nDate: Next Friday\nAgenda: Review OKRs and set budget.",
        type: type,
        metadata: { simulated: true }
      });
      toast({
        title: `Connected ${type === "email" ? "Gmail" : "Calendar"}`,
        description: "Synced 1 item and extracted facts.",
      });
    } catch (e) {
       toast({
        variant: "destructive",
        title: "Connection Failed",
        description: "Could not connect service.",
      });
    }
  };

  const getIcon = (sourceType: string) => {
    switch (sourceType) {
      case 'google_gmail': return <Mail className="w-4 h-4" />;
      case 'google_calendar': return <Calendar className="w-4 h-4" />;
      case 'google_contacts': return <FileText className="w-4 h-4" />;
      case 'linkedin_import': return <LinkIcon className="w-4 h-4" />;
      case 'manual_notes': return <FileText className="w-4 h-4" />;
      default: return <FileText className="w-4 h-4" />;
    }
  };

  const getSourceLabel = (sourceType: string) => {
    switch (sourceType) {
      case 'google_gmail': return 'Gmail';
      case 'google_calendar': return 'Google Calendar';
      case 'google_contacts': return 'Google Contacts';
      case 'linkedin_import': return 'LinkedIn';
      case 'manual_notes': return 'Manual Notes';
      default: return sourceType;
    }
  };

  const getStatusBadge = (status: string) => {
    switch (status) {
      case 'completed':
        return (
          <div className="flex items-center gap-1 text-[10px] text-green-600 bg-green-500/10 px-2 py-0.5 rounded-full border border-green-500/20">
            <CheckCircle2 className="w-3 h-3" />
            Synced
          </div>
        );
      case 'syncing':
        return (
          <div className="flex items-center gap-1 text-[10px] text-blue-600 bg-blue-500/10 px-2 py-0.5 rounded-full border border-blue-500/20">
            <Loader2 className="w-3 h-3 animate-spin" />
            Syncing
          </div>
        );
      case 'error':
        return (
          <div className="flex items-center gap-1 text-[10px] text-red-600 bg-red-500/10 px-2 py-0.5 rounded-full border border-red-500/20">
            Error
          </div>
        );
      default:
        return (
          <div className="flex items-center gap-1 text-[10px] text-yellow-600 bg-yellow-500/10 px-2 py-0.5 rounded-full border border-yellow-500/20">
            Pending
          </div>
        );
    }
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
            Connect your digital life to feed Continuum's memory.
          </p>
        </div>

        {/* Integration Cards */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <Card className="bg-card border-border shadow-sm hover:border-primary/50 transition-colors cursor-pointer" onClick={() => simulateIntegration('email')}>
            <CardHeader className="pb-3">
              <div className="w-10 h-10 rounded-lg bg-blue-500/10 text-blue-500 flex items-center justify-center mb-2">
                <Mail className="w-5 h-5" />
              </div>
              <CardTitle className="text-base">Email</CardTitle>
              <CardDescription>Gmail, Outlook</CardDescription>
            </CardHeader>
            <CardContent>
              <Button variant="secondary" className="w-full text-xs" disabled={ingest.isPending}>
                {ingest.isPending ? <Loader2 className="w-3 h-3 animate-spin" /> : "Simulate Connect"}
              </Button>
            </CardContent>
          </Card>

          <Card className="bg-card border-border shadow-sm hover:border-primary/50 transition-colors cursor-pointer" onClick={() => simulateIntegration('calendar')}>
            <CardHeader className="pb-3">
              <div className="w-10 h-10 rounded-lg bg-orange-500/10 text-orange-500 flex items-center justify-center mb-2">
                <Calendar className="w-5 h-5" />
              </div>
              <CardTitle className="text-base">Calendar</CardTitle>
              <CardDescription>GCal, Outlook</CardDescription>
            </CardHeader>
            <CardContent>
              <Button variant="secondary" className="w-full text-xs" disabled={ingest.isPending}>
                {ingest.isPending ? <Loader2 className="w-3 h-3 animate-spin" /> : "Simulate Connect"}
              </Button>
            </CardContent>
          </Card>

          <Dialog open={isOpen} onOpenChange={setIsOpen}>
            <DialogTrigger asChild>
              <Card className="bg-card border-border border-dashed shadow-sm hover:border-primary transition-colors cursor-pointer group">
                <CardHeader className="pb-3">
                  <div className="w-10 h-10 rounded-lg bg-primary/10 text-primary flex items-center justify-center mb-2 group-hover:bg-primary group-hover:text-primary-foreground transition-colors">
                    <Plus className="w-5 h-5" />
                  </div>
                  <CardTitle className="text-base">Add Note</CardTitle>
                  <CardDescription>Paste text manually</CardDescription>
                </CardHeader>
                <CardContent>
                  <Button className="w-full text-xs">Add Source</Button>
                </CardContent>
              </Card>
            </DialogTrigger>
            <DialogContent>
              <DialogHeader>
                <DialogTitle>Add Manual Source</DialogTitle>
              </DialogHeader>
              <div className="space-y-4 pt-4">
                <div className="space-y-2">
                  <Label>Source Type</Label>
                  <div className="flex gap-2">
                    <Button 
                      variant={inputType === 'note' ? 'default' : 'outline'} 
                      size="sm" 
                      onClick={() => setInputType('note')}
                    >
                      Note
                    </Button>
                    <Button 
                      variant={inputType === 'email' ? 'default' : 'outline'} 
                      size="sm" 
                      onClick={() => setInputType('email')}
                    >
                      Email
                    </Button>
                    <Button 
                      variant={inputType === 'linkedin' ? 'default' : 'outline'} 
                      size="sm" 
                      onClick={() => setInputType('linkedin')}
                    >
                      LinkedIn
                    </Button>
                  </div>
                </div>
                <div className="space-y-2">
                  <Label>Content</Label>
                  <Textarea 
                    placeholder="Paste text, meeting notes, or email content here..." 
                    className="min-h-[150px]"
                    value={noteText}
                    onChange={(e) => setNoteText(e.target.value)}
                  />
                </div>
                <Button 
                  className="w-full" 
                  onClick={handleIngest} 
                  disabled={ingest.isPending || !noteText.trim()}
                >
                  {ingest.isPending && <Loader2 className="w-4 h-4 mr-2 animate-spin" />}
                  Ingest & Extract Facts
                </Button>
              </div>
            </DialogContent>
          </Dialog>
        </div>

        {/* Connected Sources List */}
        <div>
          <h2 className="text-lg font-semibold mb-4">Connected Sources</h2>
          <div className="border border-border rounded-xl bg-card overflow-hidden">
            {isLoading ? (
               <div className="p-8 text-center text-muted-foreground">Loading...</div>
            ) : sources && sources.length > 0 ? (
              <div className="divide-y divide-border">
                {sources.map((source) => (
                  <div key={source.id} className="p-4 hover:bg-secondary/30 transition-colors flex items-start gap-4">
                    <div className="w-8 h-8 rounded bg-secondary flex items-center justify-center text-muted-foreground shrink-0 mt-1">
                      {getIcon(source.sourceType)}
                    </div>
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center justify-between mb-1">
                        <span className="font-medium text-sm">{getSourceLabel(source.sourceType)}</span>
                        <span className="text-xs text-muted-foreground">
                          {source.lastSyncAt ? format(new Date(source.lastSyncAt), "PP p") : "Never synced"}
                        </span>
                      </div>
                      <p className="text-sm text-muted-foreground">
                        Connected {source.createdAt ? format(new Date(source.createdAt), "PP") : ""}
                      </p>
                      <div className="mt-2 flex items-center gap-2">
                        {getStatusBadge(source.syncStatus)}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div className="p-8 text-center text-muted-foreground text-sm">
                No sources connected yet.
              </div>
            )}
          </div>
        </div>

      </div>
    </SidebarLayout>
  );
}
