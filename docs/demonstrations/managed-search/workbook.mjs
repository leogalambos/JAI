// SPDX-License-Identifier: BSD-4-Clause
// Copyright (c) 2026 Leo Galambos and the Egothor team
// https://www.egothor.org
import {calculate} from "./bid-model.mjs";

const names = ["Readme", "Inputs", "Delivery", "Options", "Prices", "Cash flow"];
const panel = document.querySelector("#sheet");
const tabs = document.querySelector("#sheets");
const status = document.querySelector("#status");
const reset = document.querySelector("#reset");
const currency = new Intl.NumberFormat("en", {minimumFractionDigits: 2, maximumFractionDigits: 2});
const percent = new Intl.NumberFormat("en", {style: "percent", maximumFractionDigits: 2});
const money = (value) => currency.format(value);
const rate = (value) => value === null ? "—" : percent.format(value);
let baseline;
let state;
let pending = false;
let selected = 0;
const filter = {option: "B", tier: "S1"};

function element(tag, value) {
  const node = document.createElement(tag);
  if (value !== undefined) node.textContent = value;
  return node;
}

function numericControl(label, value, update, rules = {}) {
  const input = element("input");
  input.type = "number";
  input.min = rules.min ?? 0;
  input.max = rules.max ?? 10000000;
  input.step = rules.step ?? "0.01";
  input.value = value;
  input.setAttribute("aria-label", label);
  input.addEventListener("change", () => {
    if (input.value === "" || !input.checkValidity()) {
      input.value = value;
      status.textContent = `${label}: use a value between ${input.min} and ${input.max} in increments of ${input.step}.`;
      return;
    }
    update(input.valueAsNumber);
    pending = true;
    render(input.getAttribute("aria-label"));
  });
  return input;
}

function table(title, headers, rows) {
  const wrap = element("div");
  wrap.className = "scroll";
  wrap.tabIndex = 0;
  wrap.setAttribute("role", "region");
  wrap.setAttribute("aria-label", title);
  const grid = element("table");
  const head = element("thead");
  const heading = element("tr");
  for (const header of headers) {
    const cell = element("th", header);
    cell.scope = "col";
    heading.append(cell);
  }
  head.append(heading);
  grid.append(head);
  const body = element("tbody");
  for (const values of rows) {
    const tr = element("tr");
    for (const value of values) {
      const td = element("td");
      if (value instanceof Node) td.append(value);
      else if (typeof value === "object") {
        td.textContent = value.text;
        td.className = value.shortfall ? "number shortfall" : "number";
      } else {
        td.textContent = value;
        if (typeof value === "number") td.className = "number";
      }
      tr.append(td);
    }
    body.append(tr);
  }
  grid.append(body);
  wrap.append(grid);
  panel.append(wrap);
}

const amount = (value) => ({text: money(value)});
const capacity = (value) => ({text: value < 0 ? `${value} (shortfall)` : value, shortfall: value < 0});

function readme() {
  table("Workbook methods", ["Assumption or method", "Value / source"], [
    ["Status", "Fictional bids. The provisional estimates held both commercial phase checks."],
    ["Reference inputs", "Bundled roles.csv and commercial.json. Work package demand is planning judgement."],
    ["Periods", "Months from kickoff. A six-week pilot spans the first two periods. Support starts after handover."],
    ["Capacity", "Nominal FTE uses the selected days per month. Effective role caps determine headroom."],
    ["Pricing", "EUR excluding tax. Sell price is cost ÷ (1 − target margin), rounded up to cents."],
    ["Platform and pilot", "Recurring platform allowance and separate pilot environment are assumed distinct."],
    ["Reserve", "Delivery uncertainty only. Support has no additional reserve in this model."],
    ["Cash flow", "CTB invoices 20% in M1, 30% in M2 and the balance at full handover. Receipts follow by one model period."],
    ["Excluded scope", "Taxes, FX, third-party change claims and exit charges beyond quoted scope remain unpriced."],
  ]);
}

function inputs() {
  table("Resource inputs", ["Role", "Grade", "Cost EUR/day", "Effective days/month"],
    state.roles.map((row) => [row.name, row.grade,
      numericControl(`${row.name} day rate`, row.rate, (next) => {row.rate = next;}),
      numericControl(`${row.name} available days`, row.capacity, (next) => {row.capacity = next;}, {max: 31}),
    ]));
  const fields = [
    ["margin", "Target margin (%)", 100, {max: 99}],
    ["reserve", "CTB reserve (%)", 100, {max: 100}],
    ["platform", "Delivery platform EUR/month", 1],
    ["pilot", "Separate pilot environment EUR", 1],
    ["months", "Operating months", 1, {min: 1, max: 36, step: 1}],
    ["fteDays", "Nominal FTE days/month", 1, {min: 1, max: 31}],
    ["stress", "Adverse CTB labour uplift (%)", 100, {max: 100}],
  ];
  table("Pricing assumptions", ["Assumption", "Value"], fields.map(([key, label, factor, rules]) => [
    label, numericControl(label, Number((state.policy[key] * factor).toFixed(2)),
      (next) => {state.policy[key] = next / factor;}, rules),
  ]));
  table("Service assumptions", ["Support tier", "Operator days/month", "Other RTB EUR/month"],
    state.support.map((row) => [row.id,
      numericControl(`${row.id} operator days`, row.days, (next) => {row.days = next;}, {max: 31}),
      numericControl(`${row.id} other RTB cost`, row.other, (next) => {row.other = next;}),
    ]));
}

function delivery(model) {
  panel.append(element("p", "Edit role-days by month to see the effect on effort, labour and headroom. Headroom is the smallest allowance left across the five roles."));
  table("Delivery plan", ["Option", "Month", "Phase", ...state.roles.map((role) => role.name),
    "Person-days", "FTE", "Labour EUR", "Headroom days"], model.effort.map((row, index) => [
    row.option, row.month, row.phase,
    ...row.days.map((value, role) => numericControl(`${row.option} month ${row.month} ${state.roles[role].name} days`,
      value, (next) => {state.delivery[index].days[role] = next;}, {max: 31})),
    row.total, amount(row.fte), amount(row.labour), capacity(row.headroom),
  ]));
}

function options(model) {
  table("Delivery option economics", ["Option", "Months", "Person-days", "Peak FTE", "Labour EUR",
    "Platform EUR", "Pilot EUR", "Reserve EUR", "CTB price EUR"], model.options.map((row) => [
    row.id, row.months, row.days, amount(row.peak), amount(row.labour), amount(row.platformCost),
    amount(row.pilot), amount(row.reserveCost), amount(row.ctb),
  ]));
}

function prices(model) {
  table("Client prices and modeled margins", ["Option", "Tier", "Operator days/month", "Other EUR/month",
    "RTB cost EUR/month", "RTB price EUR/month", "RTB price for period", "CTB price EUR", "Total price EUR",
    "Total cost EUR", "Base margin", "Stressed margin", "Headroom days/month"], model.prices.map((row) => [
    row.option, row.tier, row.supportDays, amount(row.other), amount(row.rtbCost), amount(row.rtb),
    amount(row.rtbPeriod), amount(row.ctb), amount(row.total), amount(row.cost), rate(row.margin),
    rate(row.stressedMargin), capacity(row.headroom),
  ]));
}

function cash(model) {
  const filters = element("div");
  filters.className = "filters";
  for (const [key, values, wording] of [
    ["option", model.options.map((row) => row.id), "Delivery option"],
    ["tier", state.support.map((row) => row.id), "Support tier"],
  ]) {
    const label = element("label", wording);
    const select = element("select");
    for (const value of values) {
      const option = element("option", value);
      option.value = value;
      select.append(option);
    }
    select.value = filter[key];
    select.setAttribute("aria-label", wording);
    select.addEventListener("change", () => {filter[key] = select.value; render(wording);});
    label.append(select);
    filters.append(label);
  }
  panel.append(filters);
  table("Monthly cash flow", ["Period", "CTB billed EUR", "RTB billed EUR", "Receipts EUR",
    "Costs EUR", "Net EUR", "Cumulative EUR"], model.cash
    .filter((row) => row.option === filter.option && row.tier === filter.tier)
    .map((row) => [row.month, amount(row.ctb), amount(row.rtb), amount(row.receipt),
      amount(row.cost), amount(row.net), amount(row.balance)]));
}

const sheets = [readme, inputs, delivery, options, prices, cash];

function render(focusLabel) {
  const model = calculate(state);
  for (const [index, item] of [...tabs.children].entries()) {
    item.setAttribute("aria-selected", String(index === selected));
    item.tabIndex = index === selected ? 0 : -1;
  }
  panel.replaceChildren(element("h2", names[selected]));
  panel.setAttribute("aria-labelledby", `sheet-tab-${selected}`);
  sheets[selected](model);
  const shortages = model.effort.filter((row) => row.headroom < 0).length;
  const ops = model.prices.some((row) => row.headroom < 0);
  status.textContent = (pending ? "Scenario edits are local to this page." : "Reviewed inputs loaded.")
    + (shortages ? ` There are ${shortages} delivery months with a role shortfall.` : "")
    + (ops ? " One or more support tiers exceed operator capacity." : "");
  if (focusLabel) {
    [...panel.querySelectorAll("[aria-label]")]
      .find((item) => item.getAttribute("aria-label") === focusLabel)?.focus();
  }
}

async function start() {
  const response = await fetch("calculator-data.json");
  if (!response.ok) throw new Error("Missing model inputs");
  baseline = await response.json();
  state = structuredClone(baseline);
  tabs.setAttribute("role", "tablist");
  panel.setAttribute("role", "tabpanel");
  names.forEach((name, index) => {
    const tab = element("button", name);
    tab.type = "button";
    tab.id = `sheet-tab-${index}`;
    tab.setAttribute("role", "tab");
    tab.setAttribute("aria-controls", "sheet");
    tab.addEventListener("click", () => {selected = index; render();});
    tab.addEventListener("keydown", (event) => {
      const direction = {ArrowLeft: -1, ArrowRight: 1}[event.key];
      if (!direction && !["Home", "End"].includes(event.key)) return;
      event.preventDefault();
      selected = direction ? (selected + names.length + direction) % names.length
        : event.key === "Home" ? 0 : names.length - 1;
      render();
      tabs.children[selected].focus();
    });
    tabs.append(tab);
  });
  reset.disabled = false;
  reset.addEventListener("click", () => {
    state = structuredClone(baseline);
    pending = false;
    render();
  });
  render();
}

start().catch(() => {
  status.textContent = "The calculator could not load. The workbook guide provides the reviewed baseline.";
});
