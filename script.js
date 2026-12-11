const CATEGORY_GROUPS = [
  {
    label: "Men",
    categories: [
      { label: "All men", value: "5" },
      { label: "Clothing", value: "2050" },
      { label: "Jackets & coats", value: "1206" },
      { label: "Hoodies & sweaters", value: "79" },
      { label: "T-shirts & tops", value: "76" },
      { label: "Trousers", value: "34" },
      { label: "Jeans", value: "257" },
      { label: "Shorts", value: "80" },
      { label: "Suits & blazers", value: "32" },
      { label: "Shoes", value: "1231" },
      { label: "Accessories", value: "82" },
    ],
  },
  {
    label: "Women",
    categories: [
      { label: "All women", value: "1904" },
      { label: "Clothing", value: "4" },
      { label: "Jackets & coats", value: "1037" },
      { label: "Hoodies & sweaters", value: "13" },
      { label: "T-shirts & tops", value: "12" },
      { label: "Trousers & leggings", value: "9" },
      { label: "Jeans", value: "183" },
      { label: "Dresses", value: "10" },
      { label: "Skirts", value: "11" },
      { label: "Shoes", value: "16" },
      { label: "Bags", value: "19" },
    ],
  },
];

const BRAND_GROUPS = [
  { label: "Sport", brands: ["Nike", "Adidas", "Jordan", "New Balance", "Puma", "Reebok", "Asics", "Vans", "Converse"] },
  { label: "Streetwear", brands: ["Supreme", "Palace", "Stussy", "Off-White", "Carhartt", "Dickies"] },
  { label: "Premium", brands: ["Ralph Lauren", "Tommy Hilfiger", "Lacoste", "Hugo Boss", "Calvin Klein", "Fred Perry"] },
  { label: "Denim", brands: ["Levi's", "Lee", "Wrangler", "Diesel", "G-Star"] },
  { label: "Outdoor", brands: ["The North Face", "Patagonia", "Arc'teryx", "Columbia", "Salomon"] },
  { label: "Luxury", brands: ["Stone Island", "CP Company", "Moncler", "Acne Studios", "Maison Margiela", "Saint Laurent"] },
];

// Vinted condition ids
const CONDITIONS = [
  { label: "New with tags", value: "6" },
  { label: "New without tags", value: "1" },
  { label: "Very good", value: "2" },
  { label: "Good", value: "3" },
  { label: "Satisfactory", value: "4" },
];

const SIZES = ["XS", "S", "M", "L", "XL"];

// values are in seconds
const INTERVALS = [
  { label: "30 s", value: "30" },
  { label: "1 min", value: "60" },
  { label: "2 min", value: "120" },
  { label: "5 min", value: "300" },
];

// what is currently selected on the page
const selected = {
  categories: new Set(),
  brands: new Set(),
  conditions: new Set(),
  sizes: new Set(),
};
let customBrands = [];
let interval = "60";


function renderCategories() {
  const container = document.getElementById("categories");
  container.innerHTML = "";

  for (const group of CATEGORY_GROUPS) {
    const label = document.createElement("div");
    label.className = "group-label";
    label.textContent = group.label;
    container.appendChild(label);

    const chips = document.createElement("div");
    chips.className = "chips";

    for (const category of group.categories) {
      const chip = document.createElement("div");
      chip.className = selected.categories.has(category.value) ? "chip active" : "chip";
      chip.textContent = category.label;
      chip.onclick = () => toggle(selected.categories, category.value);
      chips.appendChild(chip);
    }

    container.appendChild(chips);
  }
}

function renderChips(containerId, options, isActive, onClick) {
  const container = document.getElementById(containerId);
  container.innerHTML = "";

  for (const option of options) {
    const chip = document.createElement("div");
    chip.className = isActive(option.value) ? "chip active" : "chip";
    chip.textContent = option.label;
    chip.onclick = () => onClick(option.value);
    container.appendChild(chip);
  }
}

// select / unselect a value and redraw the page
function toggle(set, value) {
  if (set.has(value)) {
    set.delete(value);
  } else {
    set.add(value);
  }
  renderAll();
}

// brands are drawn in groups with a small title above each group
function renderBrands() {
  const container = document.getElementById("brands");
  container.innerHTML = "";

  const groups = [...BRAND_GROUPS];
  if (customBrands.length > 0) {
    groups.push({ label: "Your brands", brands: customBrands });
  }

  for (const group of groups) {
    const label = document.createElement("div");
    label.className = "group-label";
    label.textContent = group.label;
    container.appendChild(label);

    const chips = document.createElement("div");
    chips.className = "chips";

    for (const brand of group.brands) {
      const chip = document.createElement("div");
      chip.className = selected.brands.has(brand) ? "chip active" : "chip";
      chip.textContent = brand;
      chip.onclick = () => toggle(selected.brands, brand);
      chips.appendChild(chip);
    }

    container.appendChild(chips);
  }
}

function renderAll() {
  renderCategories();
  renderChips("conditions", CONDITIONS, v => selected.conditions.has(v), v => toggle(selected.conditions, v));

  const sizeOptions = SIZES.map(s => ({ label: s, value: s }));
  renderChips("sizes", sizeOptions, v => selected.sizes.has(v), v => toggle(selected.sizes, v));

  // only one interval can be selected
  renderChips("intervals", INTERVALS, v => v === interval, v => {
    interval = v;
    renderAll();
  });

  renderBrands();
}

function addCustomBrand() {
  const input = document.getElementById("custom-brand");
  const brand = input.value.trim();

  if (!brand) {
    return;
  }

  if (!customBrands.includes(brand)) {
    customBrands.push(brand);
  }
  selected.brands.add(brand);

  input.value = "";
  renderAll();
}

// Enter in the brand input works like the "+ Add" button
document.getElementById("custom-brand").addEventListener("keydown", event => {
  if (event.key === "Enter") {
    addCustomBrand();
  }
});

// "a, b, c" -> ["a", "b", "c"]
function splitList(text) {
  return (text || "")
    .split(",")
    .map(part => part.trim())
    .filter(part => part !== "");
}

// load the saved settings from .env, so the page shows them
async function load() {
  const response = await fetch("/config");
  const config = await response.json();

  document.getElementById("search-text").value = config.SEARCH_TEXT || "";
  document.getElementById("price-from").value = config.PRICE_FROM || "0";
  document.getElementById("price-to").value = config.PRICE_TO || "300";
  interval = config.CHECK_INTERVAL || "60";

  splitList(config.CATALOG_IDS).forEach(v => selected.categories.add(v));
  splitList(config.STATUS_IDS).forEach(v => selected.conditions.add(v));
  splitList(config.SIZES).forEach(v => selected.sizes.add(v.toUpperCase()));

  // .env can have brands in any letter case,
  // so match them back to the names shown on the page
  const knownBrands = BRAND_GROUPS.flatMap(group => group.brands);

  for (const saved of splitList(config.BRANDS)) {
    const known = knownBrands.find(b => b.toLowerCase() === saved.toLowerCase());

    if (known) {
      selected.brands.add(known);
    } else {
      customBrands.push(saved);
      selected.brands.add(saved);
    }
  }

  renderAll();
}

// send the selected settings to gui_server.py, which writes them to .env
async function save() {
  const settings = {
    SEARCH_TEXT: document.getElementById("search-text").value,
    BRANDS: [...selected.brands].join(", "),
    CATALOG_IDS: [...selected.categories].join(","),
    STATUS_IDS: [...selected.conditions].join(","),
    SIZES: [...selected.sizes].join(", "),
    PRICE_FROM: document.getElementById("price-from").value || "0",
    PRICE_TO: document.getElementById("price-to").value || "300",
    CHECK_INTERVAL: interval,
  };

  const message = document.getElementById("message");

  try {
    const response = await fetch("/save", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(settings),
    });

    const data = await response.json();
    message.textContent = data.message;
  } catch {
    message.textContent = "Could not save. Is gui_server.py still running?";
  }
}

load();