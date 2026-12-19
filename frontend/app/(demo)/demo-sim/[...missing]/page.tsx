import { notFound } from "next/navigation";

// Without this an unknown demo address would fall to the product's own
// not-found page, which loads the session and links into the product.
export default function MissingDemoPage() {
  notFound();
}
