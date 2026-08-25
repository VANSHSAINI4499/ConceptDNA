import {
  MarketingNav,
  Hero,
  WhySection,
  DemoPreview,
  HowItWorks,
  CtaBanner,
  MarketingFooter,
} from "@/components/marketing/MarketingSections";

export default function Home() {
  return (
    <>
      <MarketingNav />
      <main>
        <Hero />
        <WhySection />
        <DemoPreview />
        <HowItWorks />
        <CtaBanner />
      </main>
      <MarketingFooter />
    </>
  );
}
