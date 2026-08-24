// Static, self-contained content for the public /demo test — no database
// or backend call at runtime, by design (the demo must work for a visitor
// with no account). These 20 questions (5 per subject) were selected via a
// one-off, read-only query against the real question bank: status
// "approved", question_type "single_correct", answer_key_confidence
// exactly 1.0, text-only (no image options/stems), each hand-checked for
// exactly one correct option and no duplicate option text. Not fetched
// live — if the source bank changes, this file is regenerated the same
// way, not queried at request time.

export interface DemoOption {
  label: string;
  content: string;
  is_correct: boolean;
}

export interface DemoQuestion {
  id: string;
  subject: "Physics" | "Chemistry" | "Botany" | "Zoology";
  chapter: string;
  topic: string;
  difficulty: "easy" | "medium" | "hard";
  stem_text: string;
  options: DemoOption[];
}

export const DEMO_TIME_LIMIT_SECONDS = 20 * 60;

export const DEMO_QUESTIONS: DemoQuestion[] = [
  // --- Physics ---
  {
    id: "demo-phy-1",
    subject: "Physics",
    chapter: "Motion in a Straight Line",
    topic: "Distance and Displacement",
    difficulty: "easy",
    stem_text: "The total distance travelled by an object from initial to final position is known as...",
    options: [
      { label: "A", content: "speed", is_correct: false },
      { label: "B", content: "path length", is_correct: true },
      { label: "C", content: "displacement", is_correct: false },
      { label: "D", content: "velocity", is_correct: false },
    ],
  },
  {
    id: "demo-phy-2",
    subject: "Physics",
    chapter: "Motion in a Straight Line",
    topic: "Position, Path Length and Displacement",
    difficulty: "easy",
    stem_text:
      "Which of the following statements is/are true?\nA. For motion of the car from O to P, the magnitude of displacement is equal to the path length.\nB. For motion of car from O to P and back to Q, magnitude of displacement is equal to $240\\text{ m}$.\nC. For motion of car from O to P and back to Q, magnitude of displacement is not equal to the path length.",
    options: [
      { label: "A", content: "Only A", is_correct: false },
      { label: "B", content: "Only B", is_correct: false },
      { label: "C", content: "Only C", is_correct: false },
      { label: "D", content: "All of these", is_correct: true },
    ],
  },
  {
    id: "demo-phy-3",
    subject: "Physics",
    chapter: "Semiconductor Electronics: Materials, Devices and Simple Circuits",
    topic: "Digital Electronics and Logic Gates",
    difficulty: "medium",
    stem_text:
      "The following figure shows a logic gate circuit with two inputs A and B and the output Y. The voltage waveforms of A, B and Y are as given\nThe logic gate is:",
    options: [
      { label: "A", content: "NOR gate", is_correct: false },
      { label: "B", content: "OR gate", is_correct: false },
      { label: "C", content: "AND gate", is_correct: false },
      { label: "D", content: "NAND gate", is_correct: true },
    ],
  },
  {
    id: "demo-phy-4",
    subject: "Physics",
    chapter: "Motion in a Straight Line",
    topic: "Kinematic Equations for Uniformly Accelerated Motion",
    difficulty: "medium",
    stem_text:
      "A ball is thrown vertically upwards from the top of a tower at 5 ms^{-1}. It strikes the pond near the base of the tower after 3 seconds. The height of the tower is;\n(Take g = 10 m s^{-2})",
    options: [
      { label: "A", content: "50 m", is_correct: false },
      { label: "B", content: "40 m", is_correct: false },
      { label: "C", content: "30 m", is_correct: true },
      { label: "D", content: "20 m", is_correct: false },
    ],
  },
  {
    id: "demo-phy-5",
    subject: "Physics",
    chapter: "Units and Measurements",
    topic: "Errors in Measurement",
    difficulty: "easy",
    stem_text:
      "The percentage error in the measurement of mass and speed of a body are 2% and 3% respectively. What is the maximum percentage error in the estimation of kinetic energy?",
    options: [
      { label: "A", content: "4%", is_correct: false },
      { label: "B", content: "5%", is_correct: false },
      { label: "C", content: "8%", is_correct: true },
      { label: "D", content: "1%", is_correct: false },
    ],
  },
  // --- Chemistry ---
  {
    id: "demo-chem-1",
    subject: "Chemistry",
    chapter: "Aldehydes, Ketones and Carboxylic Acids",
    topic: "Carboxylic Acids - Acidity",
    difficulty: "easy",
    stem_text: "The acid strengths of the following decrease in the order",
    options: [
      {
        label: "A",
        content: "\\text{CCl}_3\\text{COOH} > \\text{CHCl}_2\\text{COOH} > \\text{CH}_2\\text{ClCOOH} > \\text{CH}_3\\text{COOH}",
        is_correct: true,
      },
      {
        label: "B",
        content: "\\text{CH}_3\\text{COOH} < \\text{CH}_2\\text{ClCOOH} < \\text{CHCl}_2\\text{COOH} < \\text{CCl}_3\\text{COOH}",
        is_correct: false,
      },
      {
        label: "C",
        content: "\\text{CCl}_3\\text{COOH} > \\text{CH}_3\\text{COOH} > \\text{CH}_2\\text{ClCOOH} > \\text{CHCl}_2\\text{COOH}",
        is_correct: false,
      },
      {
        label: "D",
        content: "\\text{CH}_2\\text{ClCOOH} > \\text{CHCl}_2\\text{COOH} > \\text{CCl}_3\\text{COOH} > \\text{CH}_3\\text{COOH}",
        is_correct: false,
      },
    ],
  },
  {
    id: "demo-chem-2",
    subject: "Chemistry",
    chapter: "Redox Reactions",
    topic: "Balancing of Redox Reactions",
    difficulty: "medium",
    stem_text: "The number of electrons involved in the reduction of per nitrate ion to hydrazine is:",
    options: [
      { label: "A", content: "8", is_correct: false },
      { label: "B", content: "7", is_correct: true },
      { label: "C", content: "5", is_correct: false },
      { label: "D", content: "3", is_correct: false },
    ],
  },
  {
    id: "demo-chem-3",
    subject: "Chemistry",
    chapter: "Aldehydes, Ketones and Carboxylic Acids",
    topic: "Chemical Properties of Aldehydes and Ketones",
    difficulty: "medium",
    stem_text: "2,4-DNP test and fehling test both are given by:",
    options: [
      { label: "A", content: "Acetone", is_correct: false },
      { label: "B", content: "Benzaldehyde", is_correct: false },
      { label: "C", content: "Acetaldehyde", is_correct: true },
      { label: "D", content: "Formic acid", is_correct: false },
    ],
  },
  {
    id: "demo-chem-4",
    subject: "Chemistry",
    chapter: "Biomolecules",
    topic: "Nucleic Acids",
    difficulty: "easy",
    stem_text: "The base present in RNA but not found in DNA is:",
    options: [
      { label: "A", content: "Thymine", is_correct: false },
      { label: "B", content: "Uracil", is_correct: true },
      { label: "C", content: "Adenine", is_correct: false },
      { label: "D", content: "Guanine", is_correct: false },
    ],
  },
  {
    id: "demo-chem-5",
    subject: "Chemistry",
    chapter: "Organic Chemistry - Some Basic Principles and Techniques",
    topic: "Conformations of Alkanes",
    difficulty: "medium",
    stem_text:
      "Consider the following conformation\nC$_2$ is rotated anti-clockwise 120$^{\\circ}$ about C$_2$-C$_3$ bond. The resulting conformer is:",
    options: [
      { label: "A", content: "partially eclipsed", is_correct: false },
      { label: "B", content: "fully eclipsed", is_correct: false },
      { label: "C", content: "gauche", is_correct: true },
      { label: "D", content: "staggered (anti)", is_correct: false },
    ],
  },
  // --- Botany ---
  {
    id: "demo-bot-1",
    subject: "Botany",
    chapter: "Principles of Inheritance and Variation",
    topic: "Inheritance of Two Genes",
    difficulty: "medium",
    stem_text:
      "What percentage of progeny born to parents having aaBBCc and AabbCC genotypes for certain traits will have the genotype AabbCc (considering independent segregation of all alleles)?",
    options: [
      { label: "A", content: "25", is_correct: false },
      { label: "B", content: "7", is_correct: false },
      { label: "C", content: "0", is_correct: true },
      { label: "D", content: "5", is_correct: false },
    ],
  },
  {
    id: "demo-bot-2",
    subject: "Botany",
    chapter: "Biotechnology: Principles and Processes",
    topic: "Cloning Vectors",
    difficulty: "medium",
    stem_text:
      "In an experiment, an alien piece of DNA is successfully ligated at the BamHI site of the cloning vector pBR322. The resulting recombinant plasmid is introduced into E. coli cells. Which of the following correctly describes the characteristic of the recombinant transformants?",
    options: [
      { label: "A", content: "They will grow on both ampicillin and tetracycline containing media.", is_correct: false },
      {
        label: "B",
        content: "They will grow on ampicillin containing medium but not on tetracycline containing medium.",
        is_correct: true,
      },
      {
        label: "C",
        content: "They will grow on tetracycline containing medium but not on ampicillin containing medium.",
        is_correct: false,
      },
      {
        label: "D",
        content: "They will fail to survive on either ampicillin or tetracycline containing media.",
        is_correct: false,
      },
    ],
  },
  {
    id: "demo-bot-3",
    subject: "Botany",
    chapter: "Biotechnology and its Applications",
    topic: "Biopiracy and Biopatents",
    difficulty: "easy",
    stem_text:
      "The exploitation of traditional knowledge and biological resources by multinational companies from developing nations, without compensatory payment or proper authorization, is officially termed as:",
    options: [
      { label: "A", content: "Bioremediation", is_correct: false },
      { label: "B", content: "Bio-fortification", is_correct: false },
      { label: "C", content: "Biopiracy", is_correct: true },
      { label: "D", content: "Bioprospecting", is_correct: false },
    ],
  },
  {
    id: "demo-bot-4",
    subject: "Botany",
    chapter: "Cell: The Unit of Life",
    topic: "Prokaryotic Cells",
    difficulty: "easy",
    stem_text: "Mesosome in prokaryotes are formed by the extensions of;",
    options: [
      { label: "A", content: "nuclear membrane into the nucleus.", is_correct: false },
      { label: "B", content: "plasma membrane into the cell.", is_correct: true },
      { label: "C", content: "cell wall into the cytoplasm.", is_correct: false },
      { label: "D", content: "glycocalyx into the cell.", is_correct: false },
    ],
  },
  {
    id: "demo-bot-5",
    subject: "Botany",
    chapter: "Biotechnology: Principles and Processes",
    topic: "Tools of Recombinant DNA Technology",
    difficulty: "medium",
    stem_text: "Find the mismatched pair regarding vectors.",
    options: [
      {
        label: "A",
        content: "Recombinant protein- Any protein encoding gene expressed in a heterologous host",
        is_correct: true,
      },
      { label: "B", content: "Selectable marker - Helps in identifying and eliminating transformants", is_correct: false },
      { label: "C", content: "pBR322 - An E. coli cloning vector", is_correct: false },
      { label: "D", content: "Agrobacterium tumefaciens - A pathogen used to deliver T-DNA", is_correct: false },
    ],
  },
  // --- Zoology ---
  {
    id: "demo-zoo-1",
    subject: "Zoology",
    chapter: "Structural Organisation in Animals",
    topic: "Animal Tissues",
    difficulty: "easy",
    stem_text: "What is the similarity between simple cuboidal epithelium and simple columnar epithelium?",
    options: [
      { label: "A", content: "They are composed of two layers of cells.", is_correct: false },
      { label: "B", content: "They are composed of phagocytic cells.", is_correct: false },
      { label: "C", content: "They perform the functions of secretion and absorption.", is_correct: true },
      { label: "D", content: "All of these", is_correct: false },
    ],
  },
  {
    id: "demo-zoo-2",
    subject: "Zoology",
    chapter: "Structural Organisation in Animals",
    topic: "Cockroach - Reproductive System",
    difficulty: "easy",
    stem_text: "Which of the following accurately describes the boundaries of genital pouch in male cockroaches?",
    options: [
      { label: "A", content: "Dorsally by 8th and 9th terga and ventrally by 8th sternum", is_correct: false },
      { label: "B", content: "Dorsally by 9th and 10th terga and ventrally by the 9th sternum", is_correct: true },
      { label: "C", content: "Dorsally by 9th and 10th sterna and ventrally by the 9th tergum", is_correct: false },
      { label: "D", content: "Dorsally by 7th and 8th terga and ventrally by the 7th sternum", is_correct: false },
    ],
  },
  {
    id: "demo-zoo-3",
    subject: "Zoology",
    chapter: "Locomotion and Movement",
    topic: "Structure of Contractile Proteins",
    difficulty: "easy",
    stem_text: "Which of the following proteins plays a direct role in muscle contraction?",
    options: [
      { label: "A", content: "Troponin", is_correct: true },
      { label: "B", content: "Insulin", is_correct: false },
      { label: "C", content: "Myoglobin", is_correct: false },
      { label: "D", content: "Trypsin", is_correct: false },
    ],
  },
  {
    id: "demo-zoo-4",
    subject: "Zoology",
    chapter: "Body Fluids and Circulation",
    topic: "Electrocardiograph (ECG)",
    difficulty: "easy",
    stem_text: "In a standard ECG, the QRS complex represents:",
    options: [
      { label: "A", content: "Repolarisation of the ventricles.", is_correct: false },
      { label: "B", content: "Depolarisation of the atria.", is_correct: false },
      { label: "C", content: "Depolarisation of the ventricles.", is_correct: true },
      { label: "D", content: "Repolarisation of the atria.", is_correct: false },
    ],
  },
  {
    id: "demo-zoo-5",
    subject: "Zoology",
    chapter: "Locomotion and Movement",
    topic: "Skeletal System and Joints",
    difficulty: "easy",
    stem_text: "Which of the following is present between the adjacent bones of the vertebral column?",
    options: [
      { label: "A", content: "Cartilage", is_correct: true },
      { label: "B", content: "Areolar tissue", is_correct: false },
      { label: "C", content: "Smooth muscle", is_correct: false },
      { label: "D", content: "Intercalated discs", is_correct: false },
    ],
  },
];
