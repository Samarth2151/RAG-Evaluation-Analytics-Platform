import {
  BarChart3,
  Boxes,
  Database,
  FlaskConical,
  FileText,
  GitCompareArrows,
  LayoutDashboard,
  MessageSquareText,
  Settings2
} from "lucide-react";

import type { NavigationItem } from "../types/navigation";

export const navigation: NavigationItem[] = [
  { label: "Dashboard", path: "/", icon: LayoutDashboard },
  { label: "Documents", path: "/documents", icon: FileText },
  { label: "RAG Chat", path: "/rag-chat", icon: MessageSquareText },
  { label: "Evaluation", path: "/evaluation", icon: Boxes },
  { label: "Datasets", path: "/datasets", icon: Database },
  { label: "Model comparison", path: "/comparisons", icon: GitCompareArrows },
  { label: "Experiments", path: "/experiments", icon: FlaskConical },
  { label: "Analytics", path: "/analytics", icon: BarChart3 },
  { label: "Settings", path: "/settings", icon: Settings2 }
];
