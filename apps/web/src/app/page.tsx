import {
  MarketingNav,
  Hero,
  WhySection,
  DemoPreview,
  HowItWorks,
  StatsTestimonial,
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
        <StatsTestimonial />
        <CtaBanner />
      </main>
      <MarketingFooter />
    </>
  );
}
