/* Copyright 2026 Peppy Player peppy.player@gmail.com
 * Self-contained Config Web UI for the 'clock' screensaver plugin.
 */
(function () {
  var kit = window.PeppyConfigKit;
  if (!kit || !window.PeppyPluginConfigs) return;

  var React = kit.React;
  var MUI = kit.MaterialUI;
  var Factory = kit.Factory;
  var Rgb = kit.Rgb;
  var ClockPalette = kit.ClockPalette;

  var COLOR_KEYS = [
    "hour.1", "hour.2", "hour.separator",
    "minute.1", "minute.2", "minute.separator",
    "second.1", "second.2"
  ];

   function parseRgb(str, fallback) {
    if (Array.isArray(str)) return str.slice(0, 3).map(Number);
    if (typeof str === "string" && str.trim()) {
      var parts = str.split(",").map(function (n) { return parseInt(n.trim(), 10) || 0; });
      if (parts.length >= 3) return parts.slice(0, 3);
    }
    return fallback || [0, 0, 0];
  }

  function formatRgb(arr) {
    return [arr[0] || 0, arr[1] || 0, arr[2] || 0].join(", ");
  }

  function toBool(v) {
    if (typeof v === "boolean") return v;
    return String(v || "").trim().toLowerCase() === "true";
  }

  class ClockPluginConfig extends React.Component {
    constructor(props) {
      super(props);
      this.state = {
        selectedDigit: "0"
      };
    }

    buildValues() {
      var sections = this.props.sections || {};
      var cfg = sections["Plugin Configuration"] || {};
      var colSec = sections["Colors"] || {};

      var colors = COLOR_KEYS.map(function (k) {
        return parseRgb(colSec[k], [255, 255, 255]);
      });

      return {
        "update.period": parseInt(cfg["update.period"], 10) || 1,
        "military.time.format": toBool(cfg["military.time.format"]),
        "animated": toBool(cfg["animated"]),
        "show.seconds": toBool(cfg["show.seconds"]),
        "clock.size": parseInt(cfg["clock.size"], 10) || 75,
        "type": cfg["type"] || "font",
        "font.name": cfg["font.name"] || "",
        "image.folder": cfg["image.folder"] || "1",
        "multi.color": toBool(cfg["multi.color"]),
        "color": parseRgb(cfg["color"], [255, 255, 255]),
        "colors": colors
      };
    }

    emitUpdate = (key, val) => {
      var sections = JSON.parse(JSON.stringify(this.props.sections || {}));
      sections["Plugin Configuration"] = sections["Plugin Configuration"] || {};
      sections["Colors"] = sections["Colors"] || {};

      if (key === "color") {
        sections["Plugin Configuration"]["color"] = formatRgb(val);
      } else if (key === "colors") {
        COLOR_KEYS.forEach(function (ck, idx) {
          if (val[idx]) {
            sections["Colors"][ck] = formatRgb(val[idx]);
          }
        });
      } else {
        sections["Plugin Configuration"][key] = val;
      }

      if (this.props.onChange) {
        this.props.onChange(sections);
      }
    };

    render() {
      var e = React.createElement;
      var labels = this.props.labels || {};
      var classes = this.props.classes || {};
      var fonts = this.props.fonts || [];
      var imageFolders = this.props.imageFolders || [];
      var values = this.buildValues();
      var self = this;

      var style = { width: "12rem", marginBottom: "1rem" };
      var style1 = { width: "12rem", marginTop: "1rem" };
      var colorCss = "rgb(" + values.color[0] + "," + values.color[1] + "," + values.color[2] + ")";
      var digitIdx = parseInt(this.state.selectedDigit, 10) || 0;

      return e(
        MUI.FormControl,
        { component: "fieldset" },
        Factory.createNumberTextField("update.period", values, this.emitUpdate, "sec", style, classes, labels),
        Factory.createCheckbox("military.time.format", values, this.emitUpdate, labels),
        Factory.createCheckbox("animated", values, this.emitUpdate, labels),
        Factory.createCheckbox("show.seconds", values, this.emitUpdate, labels),
        Factory.createNumberTextField("clock.size", values, this.emitUpdate, "percent", style1, classes, labels),
        e(
          "div",
          { style: { display: "flex", flexDirection: "row" } },
          e(
            MUI.FormControl,
            { style: { width: "12rem", marginTop: "1rem" } },
            e(MUI.InputLabel, { shrink: true }, labels["type"] || "Type"),
            e(
              MUI.Select,
              {
                value: values["type"],
                onChange: function (ev) { self.emitUpdate("type", ev.target.value); }
              },
              e(MUI.MenuItem, { value: "font" }, labels["font"] || "Font"),
              e(MUI.MenuItem, { value: "image" }, labels["image"] || "Image")
            )
          ),
          e(
            MUI.FormControl,
            {
              style: {
                width: "20rem",
                marginTop: "1rem",
                marginLeft: "2rem",
                display: values["type"] !== "font" ? "none" : ""
              }
            },
            e(MUI.InputLabel, { shrink: true }, labels["font.name"] || "Font Name"),
            e(
              MUI.Select,
              {
                value: values["font.name"],
                onChange: function (ev) { self.emitUpdate("font.name", ev.target.value); }
              },
              fonts.map(function (item, idx) {
                return e(MUI.MenuItem, { key: idx, value: item }, item);
              })
            )
          ),
          e(
            MUI.FormControl,
            {
              style: {
                width: "20rem",
                marginTop: "1rem",
                marginLeft: "2rem",
                display: values["type"] !== "image" ? "none" : ""
              }
            },
            e(MUI.InputLabel, { shrink: true }, labels["image.folder"] || "Folder"),
            e(
              MUI.Select,
              {
                value: values["image.folder"],
                onChange: function (ev) { self.emitUpdate("image.folder", ev.target.value); }
              },
              imageFolders.map(function (item, idx) {
                return e(MUI.MenuItem, { key: idx, value: item }, item);
              })
            )
          ),
          e(
            "div",
            {
              style: {
                marginTop: "2rem",
                marginLeft: "2rem",
                display: values["type"] !== "font" ? "none" : ""
              }
            },
            Factory.createCheckbox("multi.color", values, this.emitUpdate, labels)
          )
        ),
        e(
          MUI.FormControl,
          {
            style: {
              marginTop: "1rem",
              display: values["type"] === "image" || (values["type"] === "font" && values["multi.color"]) ? "none" : ""
            }
          },
          e("h4", { className: classes.colorsHeader }, labels["color"] || "Color"),
          e(MUI.Divider, { className: classes.colorsDivider }),
          e(
            "div",
            { className: classes.colorsPaletteRow },
            e(
              "div",
              { className: classes.slidersContainer },
              e(Rgb, {
                colorId: "color",
                labels: labels,
                classes: classes,
                red: values.color[0],
                green: values.color[1],
                blue: values.color[2],
                setColor: function (_, index, val) {
                  var next = values.color.slice();
                  next[index] = val;
                  self.emitUpdate("color", next);
                }
              })
            ),
            e("div", {
              style: {
                width: "3rem",
                height: "8rem",
                marginLeft: "1.4rem",
                borderRadius: "0.4rem",
                backgroundColor: colorCss
              }
            })
          )
        ),
        e(
          MUI.FormControl,
          {
            style: {
              marginTop: "1rem",
              display: values["type"] === "image" || (values["type"] === "font" && !values["multi.color"]) ? "none" : ""
            }
          },
          e("h4", { className: classes.colorsHeader }, labels["multi.color"] || "Multicolor"),
          e(MUI.Divider, { className: classes.colorsDivider }),
          e(
            "div",
            { className: classes.colorsPaletteRow },
            e(ClockPalette, {
              classes: classes,
              width: 320,
              height: 110,
              showSeconds: values["show.seconds"],
              colorSchema: values.colors,
              selectDigit: function (idx) { self.setState({ selectedDigit: idx }); },
              selected: this.state.selectedDigit
            }),
            e(Rgb, {
              colorId: "colors",
              labels: labels,
              classes: classes,
              red: values.colors[digitIdx][0],
              green: values.colors[digitIdx][1],
              blue: values.colors[digitIdx][2],
              setColor: function (_, index, val) {
                var nextColors = values.colors.map(function (c) { return c.slice(); });
                nextColors[digitIdx][index] = val;
                self.emitUpdate("colors", nextColors);
              }
            })
          )
        )
      );
    }
  }

  window.PeppyPluginConfigs.register("clock", ClockPluginConfig);
})();
