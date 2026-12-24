import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { mountSuspended } from "@nuxt/test-utils/runtime";
import GlitchPortrait from "~/components/GlitchPortrait.vue";
import { GLITCH_TIMELINE } from "~/composables/useGlitchCanvas";

describe("GlitchPortrait", () => {
  let requested;
  let reducedMotion;

  beforeEach(() => {
    requested = [];
    reducedMotion = false;
    vi.stubGlobal("Image", class {
      set src(value) { requested.push(value); }
      decode() { return Promise.resolve(); }
    });
    vi.stubGlobal("IntersectionObserver", class {
      constructor(callback) { this.callback = callback; }
      observe() { this.callback([{ isIntersecting: true }]); }
      disconnect() {}
    });
    vi.spyOn(window, "matchMedia").mockImplementation(() => ({
      matches: reducedMotion,
      addEventListener() {},
      removeEventListener() {},
    }));
    vi.spyOn(document, "readyState", "get").mockReturnValue("complete");
  });

  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it("shows the still photo and hides the canvas from assistive technology", async () => {
    const wrapper = await mountSuspended(GlitchPortrait, { props: { alt: "Tyler" } });
    expect(wrapper.find("img").attributes("src")).toBe("/profile_portrait.webp");
    expect(wrapper.find("img").attributes("alt")).toBe("Tyler");
    expect(wrapper.find("canvas").attributes("aria-hidden")).toBe("true");
  });

  it("keeps the still photo when WebGL is unavailable", async () => {
    const wrapper = await mountSuspended(GlitchPortrait, { props: { alt: "Tyler" } });
    await vi.waitFor(() => expect(requested).toEqual(["/profile_portrait_glitch.webp"]));
    await new Promise((resolve) => setTimeout(resolve));
    expect(wrapper.find("canvas").element.style.visibility).not.toBe("visible");
  });

  it("never requests the effect image when reduced motion is preferred", async () => {
    reducedMotion = true;
    await mountSuspended(GlitchPortrait, { props: { alt: "Tyler" } });
    await new Promise((resolve) => setTimeout(resolve));
    expect(requested).toEqual([]);
  });

  it("rests on the still photo for most of the loop", () => {
    const total = (steps) => steps.reduce((sum, [duration]) => sum + duration, 0);
    const still = GLITCH_TIMELINE.filter(([, layer]) => layer === null);
    expect(total(still) / total(GLITCH_TIMELINE)).toBeGreaterThan(0.8);
  });
});
