import { mount } from "@vue/test-utils";
import mitt from "mitt";
import { describe, expect, it, vi } from "vitest";
import { nextTick } from "vue";
import type { Events } from "@/types/emitter";
import AuthLayout from "./AuthLayout.vue";

vi.mock("vue-i18n");
// Arena: the layout checks for the login route.
vi.mock("vue-router", () => ({ useRoute: () => ({ name: "login" }) }));

vi.mock("@/composables/useBreakpoint", () => ({
  installBreakpointAttribute: vi.fn(),
}));

vi.mock("@/composables/useInputModality", () => ({
  useInputModality: () => ({ install: vi.fn() }),
}));

describe("AuthLayout", () => {
  it("renders snackbar events from auth views", async () => {
    const emitter = mitt<Events>();
    const wrapper = mount(AuthLayout, {
      global: {
        provide: { emitter },
        stubs: {
          LanguageSelector: true,
          LoginStatusWidget: true,
          RIcon: true,
          RouterView: true,
          VersionTag: true,
        },
      },
    });

    emitter.emit("snackbarShow", {
      msg: "Unable to register user",
      color: "error",
      timeout: 0,
    });
    await nextTick();

    expect(wrapper.text()).toContain("Unable to register user");
  });
});
