// SPDX-License-Identifier: BSD-4-Clause
// Copyright (c) 2026 Leo Galambos and the Egothor team
// https://www.egothor.org
/** Compute the six-sheet exercise from editable numeric inputs. */
export function calculate({roles, delivery, support, policy}) {
  const {margin, reserve, platform, pilot, months, fteDays, stress} = policy;
  const sum = (items) => items.reduce((total, item) => total + item, 0);
  const cents = (amount) => Math.round((amount + Number.EPSILON) * 100) / 100;
  const sell = (cost) => Math.ceil(cost / (1 - margin) * 100 - 1e-8) / 100;
  const effort = delivery.map((row) => ({
    ...row,
    total: sum(row.days),
    fte: sum(row.days) / fteDays,
    labour: sum(row.days.map((days, index) => days * roles[index].rate)),
    headroom: Math.min(...row.days.map((days, index) => roles[index].capacity - days)),
  }));
  const options = [...new Set(effort.map((row) => row.option))].map((id) => {
    const rows = effort.filter((row) => row.option === id);
    const labour = sum(rows.map((row) => row.labour));
    const platformCost = rows.length * platform;
    const reserveCost = (labour + platformCost + pilot) * reserve;
    const ctbCost = labour + platformCost + pilot + reserveCost;
    return {
      id, rows, months: rows.length, days: sum(rows.map((row) => row.total)),
      peak: Math.max(...rows.map((row) => row.fte)), labour, platformCost,
      pilot, reserveCost, ctbCost, ctb: sell(ctbCost),
    };
  });
  const operator = roles.at(-1);
  const prices = options.flatMap((option) => support.map((tier) => {
    const rtbCost = tier.days * operator.rate + tier.other;
    const rtb = sell(rtbCost);
    const rtbPeriod = cents(rtb * months);
    const total = cents(option.ctb + rtbPeriod);
    const cost = option.ctbCost + rtbCost * months;
    return {
      option: option.id, tier: tier.id, supportDays: tier.days, other: tier.other,
      rtbCost, rtb, rtbPeriod, ctb: option.ctb, total, cost,
      margin: total ? (total - cost) / total : null,
      stressedMargin: total ? (total - cost - option.labour * stress) / total : null,
      headroom: operator.capacity - tier.days,
    };
  }));
  const cash = prices.flatMap((price) => {
    const option = options.find((item) => item.id === price.option);
    const first = cents(option.ctb * .2);
    const second = cents(option.ctb * .3);
    const last = cents(option.ctb - first - second);
    let receipt = 0;
    let balance = 0;
    return Array.from({length: option.months + months + 1}, (_, index) => {
      const month = index + 1;
      const module = option.rows[index];
      const operating = month > option.months && month <= option.months + months;
      const ctb = month === 1 ? first : month === 2 ? second : month === option.months ? last : 0;
      const rtb = operating ? price.rtb : 0;
      const cost = module ? module.labour + platform + (month === 1 ? pilot : 0)
          + (month === option.months ? option.reserveCost : 0) : operating ? price.rtbCost : 0;
      const net = receipt - cost;
      balance += net;
      const row = {option: option.id, tier: price.tier, month, ctb, rtb, receipt, cost, net, balance};
      receipt = cents(ctb + rtb);
      return row;
    });
  });
  return {effort, options, prices, cash};
}
