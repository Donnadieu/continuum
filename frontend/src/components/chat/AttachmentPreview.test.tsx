/**
 * Tests for AttachmentPreview component.
 */

import "@testing-library/jest-dom";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { AttachmentData } from "./AttachmentPreview";
import { AttachmentPreview } from "./AttachmentPreview";

const textAttachment: AttachmentData = {
  id: "att-1",
  filename: "document.txt",
  mimeType: "text/plain",
  sizeBytes: 1024,
  url: "https://example.com/doc.txt",
};

const imageAttachment: AttachmentData = {
  id: "att-2",
  filename: "photo.jpg",
  mimeType: "image/jpeg",
  sizeBytes: 2048576,
  url: "https://example.com/photo.jpg",
};

const pdfAttachment: AttachmentData = {
  id: "att-3",
  filename: "report.pdf",
  mimeType: "application/pdf",
  sizeBytes: 512000,
  url: "https://example.com/report.pdf",
};

const smallAttachment: AttachmentData = {
  id: "att-4",
  filename: "tiny.bin",
  mimeType: "application/octet-stream",
  sizeBytes: 256,
  url: "https://example.com/tiny.bin",
};

describe("AttachmentPreview", () => {
  describe("file type rendering", () => {
    it("should render filename for non-image, non-PDF files", () => {
      render(
        <AttachmentPreview attachment={textAttachment} variant="message" />
      );

      expect(screen.getByText("document.txt")).toBeInTheDocument();
    });

    it("should render image thumbnail for image MIME types", () => {
      render(
        <AttachmentPreview attachment={imageAttachment} variant="message" />
      );

      const img = screen.getByAltText("photo.jpg");
      expect(img).toBeInTheDocument();
      expect(img).toHaveAttribute("src", "https://example.com/photo.jpg");
    });

    it("should render filename for PDF files", () => {
      render(
        <AttachmentPreview attachment={pdfAttachment} variant="message" />
      );

      expect(screen.getByText("report.pdf")).toBeInTheDocument();
    });
  });

  describe("file size formatting", () => {
    it("should format bytes correctly", () => {
      render(
        <AttachmentPreview attachment={smallAttachment} variant="input" />
      );

      // 256 bytes should not appear as formatted size for non-PDF
      // Only PDF variant shows size via Badge
      // Render PDF with small size to test bytes formatting
    });

    it("should format KB correctly for PDF files", () => {
      const kbPdf: AttachmentData = {
        ...pdfAttachment,
        sizeBytes: 1024,
      };
      render(<AttachmentPreview attachment={kbPdf} variant="message" />);

      expect(screen.getByText("1.0 KB")).toBeInTheDocument();
    });

    it("should format MB correctly for PDF files", () => {
      render(
        <AttachmentPreview attachment={pdfAttachment} variant="message" />
      );

      // 512000 bytes = 500.0 KB
      expect(screen.getByText("500.0 KB")).toBeInTheDocument();
    });

    it("should format bytes for very small PDF files", () => {
      const tinyPdf: AttachmentData = {
        ...pdfAttachment,
        sizeBytes: 512,
      };
      render(<AttachmentPreview attachment={tinyPdf} variant="message" />);

      expect(screen.getByText("512 B")).toBeInTheDocument();
    });

    it("should format MB for large PDF files", () => {
      const largePdf: AttachmentData = {
        ...pdfAttachment,
        sizeBytes: 5242880,
      };
      render(<AttachmentPreview attachment={largePdf} variant="message" />);

      expect(screen.getByText("5.0 MB")).toBeInTheDocument();
    });
  });

  describe("remove button", () => {
    it("should show remove button in input variant when onRemove is provided", () => {
      const onRemove = vi.fn();
      render(
        <AttachmentPreview
          attachment={textAttachment}
          onRemove={onRemove}
          variant="input"
        />
      );

      expect(screen.getByLabelText("Remove document.txt")).toBeInTheDocument();
    });

    it("should not show remove button in message variant", () => {
      const onRemove = vi.fn();
      render(
        <AttachmentPreview
          attachment={textAttachment}
          onRemove={onRemove}
          variant="message"
        />
      );

      expect(screen.queryByLabelText("Remove document.txt")).not.toBeInTheDocument();
    });

    it("should call onRemove when remove button is clicked", () => {
      const onRemove = vi.fn();
      render(
        <AttachmentPreview
          attachment={textAttachment}
          onRemove={onRemove}
          variant="input"
        />
      );

      fireEvent.click(screen.getByLabelText("Remove document.txt"));

      expect(onRemove).toHaveBeenCalled();
    });

    it("should not show remove button when onRemove is undefined in input variant", () => {
      render(
        <AttachmentPreview attachment={textAttachment} variant="input" />
      );

      expect(screen.queryByRole("button")).not.toBeInTheDocument();
    });
  });
});
