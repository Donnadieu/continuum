/**
 * Tests for EvidenceCard component.
 */

import "@testing-library/jest-dom";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { EvidenceCard } from "../chat/EvidenceCard";
import type { EvidenceItem } from "@/types";

// Mock date-fns format function to return predictable output
vi.mock("date-fns", () => ({
  format: (date: Date, formatString: string) => {
    // Return a simple formatted date for testing
    return "Jan 10, 2024";
  },
}));

const mockEvidence: EvidenceItem = {
  id: "ev-1",
  claim: "The user works at Acme Corporation",
  sourceType: "email",
  sourceDate: "2024-01-10T10:00:00Z",
  sourceSnippet:
    "As mentioned in my previous email, I've been working at Acme Corporation for the past three years.",
  confidence: 0.95,
  extractionMethod: "llm_extraction",
};

const mockEvidenceLowConfidence: EvidenceItem = {
  id: "ev-2",
  claim: "User might be interested in hiking",
  sourceType: "note",
  sourceDate: "2024-01-05T14:30:00Z",
  sourceSnippet: "Mentioned something about outdoor activities",
  confidence: 0.35,
  extractionMethod: "inference",
};

const mockEvidenceMediumConfidence: EvidenceItem = {
  id: "ev-3",
  claim: "User attended Stanford University",
  sourceType: "linkedin",
  sourceDate: "2024-01-08T09:00:00Z",
  sourceSnippet: "Education: Stanford University, 2010-2014",
  confidence: 0.65,
  extractionMethod: "direct",
};

describe("EvidenceCard", () => {
  const onClose = vi.fn();

  beforeEach(() => {
    vi.clearAllMocks();
  });

  describe("rendering", () => {
    it("should render nothing when evidence is null", () => {
      const { container } = render(
        <EvidenceCard evidence={null} onClose={onClose} />
      );

      expect(container.firstChild).toBeNull();
    });

    it("should render the evidence card when evidence is provided", () => {
      render(<EvidenceCard evidence={mockEvidence} onClose={onClose} />);

      expect(screen.getByText("Source Evidence")).toBeInTheDocument();
    });

    it("should render close button", () => {
      render(<EvidenceCard evidence={mockEvidence} onClose={onClose} />);

      expect(
        screen.getByRole("button", { name: /close evidence panel/i })
      ).toBeInTheDocument();
    });

    it("should call onClose when close button is clicked", async () => {
      const user = userEvent.setup();
      render(<EvidenceCard evidence={mockEvidence} onClose={onClose} />);

      const closeButton = screen.getByRole("button", {
        name: /close evidence panel/i,
      });
      await user.click(closeButton);

      expect(onClose).toHaveBeenCalledTimes(1);
    });
  });

  describe("claim display", () => {
    it("should display the claim text", () => {
      render(<EvidenceCard evidence={mockEvidence} onClose={onClose} />);

      expect(
        screen.getByText('"The user works at Acme Corporation"')
      ).toBeInTheDocument();
    });

    it("should have a 'Claim' section label", () => {
      render(<EvidenceCard evidence={mockEvidence} onClose={onClose} />);

      expect(screen.getByText("Claim")).toBeInTheDocument();
    });
  });

  describe("confidence score rendering", () => {
    it("should display the confidence score section label", () => {
      render(<EvidenceCard evidence={mockEvidence} onClose={onClose} />);

      expect(screen.getByText("Confidence Score")).toBeInTheDocument();
    });

    it("should display high confidence (>= 0.8) with 'High' label", () => {
      render(<EvidenceCard evidence={mockEvidence} onClose={onClose} />);

      expect(screen.getByText("High")).toBeInTheDocument();
      expect(screen.getByText("95%")).toBeInTheDocument();
    });

    it("should display high confidence with green color", () => {
      render(<EvidenceCard evidence={mockEvidence} onClose={onClose} />);

      const highLabel = screen.getByText("High");
      expect(highLabel).toHaveClass("text-green-500");
    });

    it("should display medium confidence (>= 0.5, < 0.8) with 'Medium' label", () => {
      render(
        <EvidenceCard evidence={mockEvidenceMediumConfidence} onClose={onClose} />
      );

      expect(screen.getByText("Medium")).toBeInTheDocument();
      expect(screen.getByText("65%")).toBeInTheDocument();
    });

    it("should display medium confidence with yellow color", () => {
      render(
        <EvidenceCard evidence={mockEvidenceMediumConfidence} onClose={onClose} />
      );

      const mediumLabel = screen.getByText("Medium");
      expect(mediumLabel).toHaveClass("text-yellow-500");
    });

    it("should display low confidence (< 0.5) with 'Low' label", () => {
      render(
        <EvidenceCard evidence={mockEvidenceLowConfidence} onClose={onClose} />
      );

      expect(screen.getByText("Low")).toBeInTheDocument();
      expect(screen.getByText("35%")).toBeInTheDocument();
    });

    it("should display low confidence with red color", () => {
      render(
        <EvidenceCard evidence={mockEvidenceLowConfidence} onClose={onClose} />
      );

      const lowLabel = screen.getByText("Low");
      expect(lowLabel).toHaveClass("text-red-500");
    });

    it("should display progress bar for confidence", () => {
      render(<EvidenceCard evidence={mockEvidence} onClose={onClose} />);

      // Progress component from Radix UI renders with role="progressbar"
      const progressBar = document.querySelector('[role="progressbar"]');
      expect(progressBar).toBeInTheDocument();
    });
  });

  describe("source details", () => {
    it("should display source type badge", () => {
      render(<EvidenceCard evidence={mockEvidence} onClose={onClose} />);

      expect(screen.getByText("email")).toBeInTheDocument();
    });

    it("should display source date when provided", () => {
      render(<EvidenceCard evidence={mockEvidence} onClose={onClose} />);

      expect(screen.getByText("Jan 10, 2024")).toBeInTheDocument();
    });

    it("should display different source types correctly", () => {
      render(
        <EvidenceCard evidence={mockEvidenceLowConfidence} onClose={onClose} />
      );

      expect(screen.getByText("note")).toBeInTheDocument();
    });

    it("should display linkedin source type", () => {
      render(
        <EvidenceCard evidence={mockEvidenceMediumConfidence} onClose={onClose} />
      );

      expect(screen.getByText("linkedin")).toBeInTheDocument();
    });
  });

  describe("extraction method display", () => {
    it("should display extraction method", () => {
      render(<EvidenceCard evidence={mockEvidence} onClose={onClose} />);

      expect(screen.getByText("llm_extraction")).toBeInTheDocument();
    });

    it("should display 'direct' extraction method", () => {
      render(
        <EvidenceCard evidence={mockEvidenceMediumConfidence} onClose={onClose} />
      );

      expect(screen.getByText("direct")).toBeInTheDocument();
    });

    it("should display 'inference' extraction method", () => {
      render(
        <EvidenceCard evidence={mockEvidenceLowConfidence} onClose={onClose} />
      );

      expect(screen.getByText("inference")).toBeInTheDocument();
    });

    it("should have extraction method section label", () => {
      render(<EvidenceCard evidence={mockEvidence} onClose={onClose} />);

      expect(screen.getByText("Extraction Method")).toBeInTheDocument();
    });
  });

  describe("source snippet (original excerpt)", () => {
    it("should display original excerpt section label", () => {
      render(<EvidenceCard evidence={mockEvidence} onClose={onClose} />);

      expect(screen.getByText("Original Excerpt")).toBeInTheDocument();
    });

    it("should display the source snippet text", () => {
      render(<EvidenceCard evidence={mockEvidence} onClose={onClose} />);

      expect(
        screen.getByText(
          "As mentioned in my previous email, I've been working at Acme Corporation for the past three years."
        )
      ).toBeInTheDocument();
    });

    it("should render snippet in a monospace font", () => {
      render(<EvidenceCard evidence={mockEvidence} onClose={onClose} />);

      const snippet = screen.getByText(/been working at Acme Corporation/);
      expect(snippet).toHaveClass("font-mono");
    });
  });

  describe("view full source button", () => {
    it("should render view full source button", () => {
      render(<EvidenceCard evidence={mockEvidence} onClose={onClose} />);

      expect(
        screen.getByRole("button", { name: /view full source/i })
      ).toBeInTheDocument();
    });

    it("should have external link icon in view source button", () => {
      render(<EvidenceCard evidence={mockEvidence} onClose={onClose} />);

      const button = screen.getByRole("button", { name: /view full source/i });
      // Check for SVG within the button (ExternalLink icon)
      const svg = button.querySelector("svg");
      expect(svg).toBeInTheDocument();
    });
  });

  describe("layout and styling", () => {
    it("should have slide-in animation class", () => {
      render(<EvidenceCard evidence={mockEvidence} onClose={onClose} />);

      const card = document.querySelector(".slide-in-from-right");
      expect(card).toBeInTheDocument();
    });

    it("should be positioned absolutely on the right", () => {
      render(<EvidenceCard evidence={mockEvidence} onClose={onClose} />);

      const card = document.querySelector(".absolute.right-0");
      expect(card).toBeInTheDocument();
    });
  });

  describe("edge cases", () => {
    it("should handle evidence without source date", () => {
      const evidenceNoDate: EvidenceItem = {
        ...mockEvidence,
        sourceDate: "",
      };

      render(<EvidenceCard evidence={evidenceNoDate} onClose={onClose} />);

      // Should render without crashing
      expect(screen.getByText("Source Evidence")).toBeInTheDocument();
    });

    it("should handle evidence with zero confidence", () => {
      const zeroConfidence: EvidenceItem = {
        ...mockEvidence,
        confidence: 0,
      };

      render(<EvidenceCard evidence={zeroConfidence} onClose={onClose} />);

      expect(screen.getByText("Low")).toBeInTheDocument();
      expect(screen.getByText("0%")).toBeInTheDocument();
    });

    it("should handle evidence with 100% confidence", () => {
      const fullConfidence: EvidenceItem = {
        ...mockEvidence,
        confidence: 1.0,
      };

      render(<EvidenceCard evidence={fullConfidence} onClose={onClose} />);

      expect(screen.getByText("High")).toBeInTheDocument();
      expect(screen.getByText("100%")).toBeInTheDocument();
    });

    it("should handle edge confidence at 0.5 boundary", () => {
      const boundaryConfidence: EvidenceItem = {
        ...mockEvidence,
        confidence: 0.5,
      };

      render(<EvidenceCard evidence={boundaryConfidence} onClose={onClose} />);

      expect(screen.getByText("Medium")).toBeInTheDocument();
      expect(screen.getByText("50%")).toBeInTheDocument();
    });

    it("should handle edge confidence at 0.8 boundary", () => {
      const boundaryConfidence: EvidenceItem = {
        ...mockEvidence,
        confidence: 0.8,
      };

      render(<EvidenceCard evidence={boundaryConfidence} onClose={onClose} />);

      expect(screen.getByText("High")).toBeInTheDocument();
      expect(screen.getByText("80%")).toBeInTheDocument();
    });

    it("should handle long claim text", () => {
      const longClaim: EvidenceItem = {
        ...mockEvidence,
        claim:
          "This is a very long claim that spans multiple lines and contains a lot of detailed information about the user that was extracted from various sources in the system",
      };

      render(<EvidenceCard evidence={longClaim} onClose={onClose} />);

      expect(screen.getByText(`"${longClaim.claim}"`)).toBeInTheDocument();
    });

    it("should handle long source snippet", () => {
      const longSnippet: EvidenceItem = {
        ...mockEvidence,
        sourceSnippet:
          "Lorem ipsum dolor sit amet, consectetur adipiscing elit. Sed do eiusmod tempor incididunt ut labore et dolore magna aliqua. Ut enim ad minim veniam, quis nostrud exercitation ullamco laboris nisi ut aliquip ex ea commodo consequat.",
      };

      render(<EvidenceCard evidence={longSnippet} onClose={onClose} />);

      expect(screen.getByText(longSnippet.sourceSnippet)).toBeInTheDocument();
    });
  });

  describe("accessibility", () => {
    it("should have proper aria-label on close button", () => {
      render(<EvidenceCard evidence={mockEvidence} onClose={onClose} />);

      expect(
        screen.getByLabelText("Close evidence panel")
      ).toBeInTheDocument();
    });

    it("should have proper aria-label on view source button", () => {
      render(<EvidenceCard evidence={mockEvidence} onClose={onClose} />);

      expect(screen.getByLabelText("View full source")).toBeInTheDocument();
    });

    it("should have section labels for screen readers", () => {
      render(<EvidenceCard evidence={mockEvidence} onClose={onClose} />);

      expect(screen.getByText("Claim")).toBeInTheDocument();
      expect(screen.getByText("Confidence Score")).toBeInTheDocument();
      expect(screen.getByText("Source Details")).toBeInTheDocument();
      expect(screen.getByText("Original Excerpt")).toBeInTheDocument();
    });
  });
});
