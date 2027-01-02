import { SLUGS } from "@/lib/slugs";
import ModuleView from "./view";

export const dynamicParams = false;
export const generateStaticParams = () => SLUGS.map((module) => ({ module }));

export default async function Page({ params }: { params: Promise<{ module: string }> }) {
  return <ModuleView slug={(await params).module} />;
}
