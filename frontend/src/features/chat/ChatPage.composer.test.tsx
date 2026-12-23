import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import { ToastProvider } from "../../components/feedback/ToastProvider";
import { ChatPage } from "./ChatPage";
import { RunningAnswersProvider } from "./runningAnswers";

// The question limit: the backend's RETRIEVAL_MAX_QUERY_CHARACTERS (4000), counted in code points.
const TOO_LONG_HINT = /^Câu hỏi dài hơn 4\.000 ký tự/;

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

function renderChat() {
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    void init;
    const path = new URL(typeof input === "string" ? input : input instanceof URL ? input.href : input.url, "http://localhost").pathname;
    if (path === "/api/v1/chat/sessions") return json({ data: [], meta: { page: 1, page_size: 50, total: 0, total_pages: 0 } });
    if (path === "/api/v1/chat/active") return json({ data: [], meta: null });
    return json({ error: { code: "RESOURCE_NOT_FOUND", message: "Not found.", details: null, request_id: "req-test" } }, 404);
  });
  vi.stubGlobal("fetch", fetchMock);
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <RunningAnswersProvider>
        <ToastProvider>
          <MemoryRouter initialEntries={["/chat"]}>
            <ChatPage />
          </MemoryRouter>
        </ToastProvider>
      </RunningAnswersProvider>
    </QueryClientProvider>,
  );
  const posts = () => fetchMock.mock.calls.filter(([, init]) => init?.method === "POST");
  return { user: userEvent.setup(), posts };
}

/** Replaces the composer's text the way a paste does: in one input event. */
async function enter(user: ReturnType<typeof userEvent.setup>, text: string) {
  const box = await screen.findByRole("textbox", { name: "Câu hỏi" });
  await user.clear(box);
  await user.click(box);
  await user.paste(text);
  return box;
}

const send = () => screen.getByRole("button", { name: "Gửi câu hỏi" });
const counter = () => document.getElementById("chat-composer-count");

beforeAll(() => {
  Element.prototype.scrollTo ??= () => {};
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("question length in the composer", () => {
  it("exactly 4.000 characters can be sent; spaces around them do not count, as the backend strips them", async () => {
    const { user } = renderChat();
    expect(await screen.findByText("Chưa có cuộc trò chuyện nào.")).toBeInTheDocument();

    const box = await enter(user, `  ${"a".repeat(4_000)}\n`);
    expect(counter()).toHaveTextContent("4.000 / 4.000");
    expect(counter()).not.toHaveClass("text-danger");
    expect(box).not.toHaveAttribute("aria-invalid");
    expect(send()).toBeEnabled();
    expect(screen.queryByText(TOO_LONG_HINT)).not.toBeInTheDocument();
  });

  it("4.001 characters: the counter turns to the warning colour, Gửi is locked with a reason, Ctrl+Enter sends nothing", async () => {
    const { user, posts } = renderChat();
    const box = await enter(user, "a".repeat(4_001));

    expect(counter()).toHaveTextContent("4.001 / 4.000");
    expect(counter()).toHaveClass("text-danger");
    expect(box).toHaveAttribute("aria-invalid", "true");
    expect(send()).toBeDisabled();
    expect(screen.getByText(TOO_LONG_HINT)).toHaveAttribute("id", "chat-composer-hint"); // Gửi's description
    expect(box).toBeEnabled(); // the text stays editable, to be shortened

    await user.keyboard("{Control>}{Enter}{/Control}");
    expect(posts()).toEqual([]);
  });

  it("counts an emoji or another character outside the BMP once, as Python's len() does", async () => {
    const { user } = renderChat();
    const atLimit = `${"a".repeat(3_998)}😀👍`; // 4.000 code points, 4.002 UTF-16 units
    expect(atLimit.length).toBe(4_002);

    await enter(user, atLimit);
    expect(counter()).toHaveTextContent("4.000 / 4.000");
    expect(send()).toBeEnabled();

    await enter(user, `${"a".repeat(3_999)}😀𝟙`); // 4.001 code points
    expect(counter()).toHaveTextContent("4.001 / 4.000");
    expect(send()).toBeDisabled();
  });

  it("a long pasted text shows the counter only past 3.500, and Gửi comes back once it is cut to the limit", async () => {
    const { user } = renderChat();
    const paragraph = "Điều 7. Người lao động được nghỉ 12 ngày phép năm, hưởng nguyên lương.\n"; // 71 characters
    const pasted = paragraph.repeat(100).trim(); // 7.099 characters

    await enter(user, "a".repeat(3_500));
    expect(counter()).toBeNull();

    await enter(user, "a".repeat(3_501));
    expect(counter()).toHaveTextContent("3.501 / 4.000");
    expect(counter()).not.toHaveClass("text-danger");
    expect(send()).toBeEnabled();

    await enter(user, pasted);
    expect(counter()).toHaveTextContent("7.099 / 4.000");
    expect(send()).toBeDisabled();
    expect(screen.getByText(TOO_LONG_HINT)).toBeInTheDocument();

    await enter(user, [...pasted].slice(0, 4_000).join(""));
    expect(counter()).toHaveTextContent("4.000 / 4.000");
    expect(send()).toBeEnabled();
    expect(screen.queryByText(TOO_LONG_HINT)).not.toBeInTheDocument();
  });
});
