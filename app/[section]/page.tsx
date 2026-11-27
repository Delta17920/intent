import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { Console } from "../../components/console";
import { pages, type Section } from "../../components/sections";
import { Store } from "../../components/store";

type Props = PageProps<"/[section]">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { section } = await params;
  return { title: section === "store" ? "Storefront" : pages[section as Section]?.title };
}

export default async function SectionPage({ params, searchParams }: Props) {
  const { section } = await params;
  if (section === "store") return <Store />;
  if (!Object.hasOwn(pages, section)) notFound();
  const query = await searchParams;
  return <Console section={section as Section} initialExample={typeof query.example === "string" ? query.example : ""} initialRun={typeof query.run === "string" ? query.run : ""} />;
}
