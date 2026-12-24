import GlitchPortrait from "../../components/GlitchPortrait.vue";

export default {
  title: "Components/Glitch portrait",
  component: GlitchPortrait,
  tags: ["autodocs"],
  parameters: {
    docs: {
      description: {
        component:
          "A still black-and-white photo with short WebGL glitches drawn over it. The effect image loads after the page does, and only while the portrait is on screen. Visitors who prefer reduced motion, or whose browser has no WebGL, keep the still photo.",
      },
    },
  },
  args: { alt: "Tyler Ingersoll" },
  render: (args) => ({
    components: { GlitchPortrait },
    setup: () => ({ args }),
    template: '<GlitchPortrait v-bind="args" style="width:320px;aspect-ratio:1" />',
  }),
};
export const Default = {};
