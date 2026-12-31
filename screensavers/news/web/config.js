/* Copyright 2026 Peppy Player peppy.player@gmail.com
 * Self-contained Config Web UI for the 'news' screensaver plugin.
 */
(function () {
  var kit = window.PeppyConfigKit;
  if (!kit || !window.PeppyPluginConfigs) return;

  var React = kit.React;
  var MUI = kit.MaterialUI;
  var COLOR_DARK = kit.COLOR_DARK;
  var COLOR_MEDIUM = kit.COLOR_MEDIUM;
  var ALL_OPTION = "__ALL__";

  function toBool(v, fallback) {
    if (typeof v === "boolean") return v;
    if (v === undefined || v === null || v === "") return fallback;
    return String(v).trim().toLowerCase() === "true";
  }

  class NewsPluginConfig extends React.Component {
    constructor(props) {
      super(props);
      this.state = {
        subTab: 0,
        loadingFeeds: true,
        updatingCatalog: false,
        catalogFeeds: [],
        activeFeeds: [],
        selectedRegistry: ALL_OPTION,
        selectedTopic: ALL_OPTION,
        customName: "",
        customTopic: "News",
        customUrl: "",
        statusMessage: ""
      };
      this.pollTimer = null;
    }

    componentDidMount() {
      this.loadFeedsData();
    }

    componentDidUpdate(prevProps) {
      if (prevProps.language !== this.props.language) {
        this.setState({
          selectedRegistry: ALL_OPTION,
          selectedTopic: ALL_OPTION
        });
      }
    }

    componentWillUnmount() {
      if (this.pollTimer) {
        clearInterval(this.pollTimer);
      }
    }

    t(key, fallback) {
      var labels = this.props.labels || {};
      return labels[key] || fallback;
    }

    normalizeBaseLang(lang) {
      if (!lang) return "English";
      var base = String(lang).split("-")[0].trim();
      var codeMap = {
        cs: "Czech",
        nl: "Dutch",
        en: "English",
        fr: "French",
        de: "German",
        it: "Italian",
        pl: "Polish",
        ru: "Russian",
        es: "Spanish"
      };
      return codeMap[base.toLowerCase()] || base || "English";
    }

    resolveCatalogLanguage(catalogFeeds, rawLang) {
      var baseLang = this.normalizeBaseLang(rawLang);
      if (!baseLang) return ALL_OPTION;
      var found = catalogFeeds.find(function (f) {
        return f.language && f.language.toLowerCase() === baseLang.toLowerCase();
      });
      return found ? found.language : ALL_OPTION;
    }

    loadFeedsData = () => {
      var self = this;
      this.setState({ loadingFeeds: true });
      Promise.all([
        fetch("/api/news").then(function (r) { return r.json(); }),
        fetch("/api/news/catalog").then(function (r) { return r.json(); })
      ])
        .then(function (res) {
          var feedsRes = res[0] || {};
          var catRes = res[1] || {};
          self.setState({
            loadingFeeds: false,
            activeFeeds: Array.isArray(feedsRes.feeds) ? feedsRes.feeds : [],
            catalogFeeds: Array.isArray(catRes.feeds) ? catRes.feeds : []
          });
        })
        .catch(function (err) {
          self.setState({
            loadingFeeds: false,
            statusMessage: "Error loading news feeds: " + err.message
          });
        });
    };

    handleConfigChange = (key, value) => {
      var sections = JSON.parse(JSON.stringify(this.props.sections || {}));
      sections["Plugin Configuration"] = sections["Plugin Configuration"] || {};
      if (typeof value === "boolean") {
        sections["Plugin Configuration"][key] = value ? "True" : "False";
      } else {
        sections["Plugin Configuration"][key] = value;
      }
      if (this.props.onChange) {
        this.props.onChange(sections);
      }
    };

    persistActiveFeeds = (updatedFeeds, message) => {
      var self = this;
      this.setState({
        activeFeeds: updatedFeeds,
        statusMessage: message || ""
      });
      fetch("/api/news", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ feeds: updatedFeeds })
      }).catch(function (err) {
        self.setState({ statusMessage: "Failed to save feeds: " + err.message });
      });
    };

    handleAddCustomFeed = () => {
      var url = this.state.customUrl.trim();
      if (!url) return;
      if (this.state.activeFeeds.some(function (f) { return f.url === url; })) {
        this.setState({ statusMessage: "Feed URL is already in active list." });
        return;
      }
      var lang = this.normalizeBaseLang(this.props.language || "English") || "English";
      var item = {
        registry: "Custom",
        language: lang,
        topic: this.state.customTopic.trim() || "News",
        name: this.state.customName.trim() || url,
        url: url
      };
      this.setState({ customName: "", customUrl: "" });
      this.persistActiveFeeds(this.state.activeFeeds.concat([item]), "");
    };

    handleRemoveFeed = (feedUrl) => {
      var updated = this.state.activeFeeds.filter(function (f) { return f.url !== feedUrl; });
      this.persistActiveFeeds(updated, "");
    };

    handleMoveFeed = (visibleIndex, delta) => {
      var displayLang = this.normalizeBaseLang(this.props.language || "English");
      var visible = this.state.activeFeeds.filter(function (f) {
        return !displayLang || (f.language || "").toLowerCase() === displayLang.toLowerCase();
      });
      var others = this.state.activeFeeds.filter(function (f) {
        return displayLang && (f.language || "").toLowerCase() !== displayLang.toLowerCase();
      });
      var targetIdx = visibleIndex + delta;
      if (targetIdx < 0 || targetIdx >= visible.length) return;
      var moved = visible.splice(visibleIndex, 1)[0];
      visible.splice(targetIdx, 0, moved);
      this.persistActiveFeeds(others.concat(visible), "");
    };

    handleUpdateCatalog = () => {
      var self = this;
      if (this.state.updatingCatalog) return;
      this.setState({
        updatingCatalog: true,
        statusMessage: this.t("updating.catalog", "Updating Catalog...")
      });

      fetch("/api/news/catalog/update", { method: "POST" })
        .then(function (r) { return r.json(); })
        .then(function () {
          self.pollTimer = setInterval(function () {
            fetch("/api/news/catalog/status")
              .then(function (r) { return r.json(); })
              .then(function (st) {
                if (!st.updating) {
                  clearInterval(self.pollTimer);
                  self.pollTimer = null;
                  self.setState({
                    updatingCatalog: false,
                    statusMessage: st.status === "error"
                      ? ("Catalog update failed: " + st.error)
                      : (self.t("rss.catalog", "RSS Catalog") + ": " + st.count)
                  });
                  if (st.status !== "error") {
                    self.loadFeedsData();
                  }
                }
              })
              .catch(function () {});
          }, 1500);
        })
        .catch(function (err) {
          self.setState({
            updatingCatalog: false,
            statusMessage: "Catalog update error: " + err.message
          });
        });
    };
    renderConfigTab() {
      var e = React.createElement;
      var classes = this.props.classes || {};
      var sections = this.props.sections || {};
      var cfg = sections["Plugin Configuration"] || {};
      var self = this;

      var fieldStyle = { width: "22rem", marginBottom: "1rem" };
      var inputProps = {
        style: { height: "3.2rem" },
        classes: { notchedOutline: classes.notchedOutline }
      };
      var labelProps = { style: { color: COLOR_DARK } };

      function numField(key, labelKey, fallbackLabel, step) {
        var ip = step ? Object.assign({}, inputProps, { inputProps: { step: step } }) : inputProps;
        return e(MUI.TextField, {
          label: self.t(labelKey, fallbackLabel),
          type: "number",
          variant: "outlined",
          fullWidth: true,
          style: fieldStyle,
          InputLabelProps: labelProps,
          InputProps: ip,
          value: cfg[key] !== undefined ? cfg[key] : "",
          onChange: function (ev) { self.handleConfigChange(key, ev.target.value); }
        });
      }

      function textField(key, labelKey, fallbackLabel) {
        return e(MUI.TextField, {
          label: self.t(labelKey, fallbackLabel),
          variant: "outlined",
          fullWidth: true,
          style: fieldStyle,
          InputLabelProps: labelProps,
          InputProps: inputProps,
          value: cfg[key] !== undefined ? cfg[key] : "",
          onChange: function (ev) { self.handleConfigChange(key, ev.target.value); }
        });
      }

      function boolField(key, labelKey, fallbackLabel, defaultVal, extraStyle) {
        return e(MUI.FormControlLabel, {
          style: Object.assign({ width: "22rem" }, extraStyle || {}),
          control: e(MUI.Checkbox, {
            checked: toBool(cfg[key], defaultVal),
            style: { color: COLOR_DARK },
            onChange: function (ev) { self.handleConfigChange(key, ev.target.checked); }
          }),
          label: self.t(labelKey, fallbackLabel)
        });
      }

      return e(
        MUI.FormControl,
        {
          component: "fieldset",
          style: { display: "flex", flexDirection: "column", paddingTop: "1.2rem", width: "22rem" }
        },
        numField("rss.refresh.minutes", "rss.refresh.minutes", "RSS Refresh (minutes)"),
        numField("max.items.per.feed", "max.items.per.feed", "Max Items Per Feed"),
        numField("depth.layers", "depth.layers", "Depth Layers"),
        numField("max.streams", "max.simultaneous.streams", "Max Simultaneous Streams"),
        numField("base.speed", "base.scroll.speed", "Base Scroll Speed", "0.2"),
        numField("min.font.size", "min.font.size", "Min Font Size (px)"),
        numField("max.font.size", "max.font.size", "Max Font Size (px)"),
        textField("foreground.color", "foreground.color", "Foreground Color (R, G, B)"),
        textField("background.color", "background.color", "Background Color (R, G, B)"),
        boolField("filter.by.language", "filter.by.language", "Filter Feeds by Active Player Language", true, { marginBottom: "0.4rem" }),
        boolField("overlay.show.qr", "overlay.show.qr", "Show QR Code in Article Overlay", true)
      );
    }
    renderFeedsEditorTab() {
      var e = React.createElement;
      var classes = this.props.classes || {};
      var lang = this.props.language;
      var self = this;

      var updatingCatalog = this.state.updatingCatalog;
      var catalogFeeds = this.state.catalogFeeds;
      var activeFeeds = this.state.activeFeeds;
      var selectedRegistry = this.state.selectedRegistry;
      var selectedTopic = this.state.selectedTopic;

      var displayLang = this.normalizeBaseLang(lang || "English") || "English";
      var targetLang = this.resolveCatalogLanguage(catalogFeeds, lang);
      var filterLang = targetLang !== ALL_OPTION ? targetLang : displayLang;

      var visibleActiveFeeds = activeFeeds.filter(function (f) {
        return (f.language || "").toLowerCase() === displayLang.toLowerCase();
      });

      var activeUrlSet = new Set(activeFeeds.map(function (f) { return f.url; }));
      var langCatalog = catalogFeeds.filter(function (f) {
        return (f.language || "").toLowerCase() === filterLang.toLowerCase();
      });

      var registries = Array.from(new Set(langCatalog.map(function (f) { return f.registry; }).filter(Boolean))).sort();
      var topics = Array.from(
        new Set(
          langCatalog
            .filter(function (f) { return selectedRegistry === ALL_OPTION || f.registry === selectedRegistry; })
            .map(function (f) { return f.topic; })
            .filter(Boolean)
        )
      ).sort();

      var filteredCatalog = langCatalog.filter(function (f) {
        if (selectedRegistry !== ALL_OPTION && f.registry !== selectedRegistry) return false;
        if (selectedTopic !== ALL_OPTION && f.topic !== selectedTopic) return false;
        return true;
      });

      var registryLabel = this.t("registry", "Registry");
      var topicLabel = this.t("topic", "Topic");

      return e(
        "div",
        { style: { paddingTop: "1rem" } },
        e(
          "div",
          { style: { display: "flex", justifyContent: "flex-end", alignItems: "center", marginBottom: "0.8rem" } },
          e(
            MUI.Button,
            {
              variant: "contained",
              className: classes.addButton,
              style: { justifyContent: "flex-start", marginTop: 0, marginBottom: 0 },
              disabled: updatingCatalog,
              onClick: this.handleUpdateCatalog
            },
            updatingCatalog ? this.t("updating.catalog", "Updating Catalog...") : this.t("update.catalog", "Update Catalog"),
            updatingCatalog ? e(MUI.CircularProgress, { size: 16, style: { marginLeft: "0.8rem" } }) : null
          )
        ),
        e(
          "div",
          { style: { display: "flex", gap: "1.2rem", alignItems: "flex-end" } },
          // LEFT PANEL: RSS Catalog
          e(
            "div",
            { style: { flex: 1, minWidth: 0, display: "flex", flexDirection: "column" } },
            e(
              MUI.Typography,
              { variant: "subtitle2", style: { color: COLOR_DARK, marginBottom: "0.6rem", fontWeight: 600 } },
              this.t("rss.catalog", "RSS Catalog") + " — " + displayLang + " (" + filteredCatalog.length + ")"
            ),
            e(
              "div",
              { style: { display: "flex", gap: "0.5rem", marginBottom: "0.6rem" } },
              e(
                MUI.FormControl,
                { variant: "outlined", size: "small", style: { flex: 1 } },
                e(MUI.InputLabel, null, registryLabel),
                e(
                  MUI.Select,
                  {
                    value: selectedRegistry,
                    label: registryLabel,
                    onChange: function (ev) { self.setState({ selectedRegistry: ev.target.value }); }
                  },
                  [e(MUI.MenuItem, { key: "all", value: ALL_OPTION }, this.t("all.registries", "All Registries"))].concat(
                    registries.map(function (r) { return e(MUI.MenuItem, { key: r, value: r }, r); })
                  )
                )
              ),
              e(
                MUI.FormControl,
                { variant: "outlined", size: "small", style: { flex: 1 } },
                e(MUI.InputLabel, null, topicLabel),
                e(
                  MUI.Select,
                  {
                    value: selectedTopic,
                    label: topicLabel,
                    onChange: function (ev) { self.setState({ selectedTopic: ev.target.value }); }
                  },
                  [e(MUI.MenuItem, { key: "all", value: ALL_OPTION }, this.t("all.topics", "All Topics"))].concat(
                    topics.map(function (t) { return e(MUI.MenuItem, { key: t, value: t }, t); })
                  )
                )
              )
            ),
            e(
              "div",
              { style: { height: "25rem", overflow: "auto", border: "1px solid #d0d7de", borderRadius: "4px", backgroundColor: "#fff" } },
              e(
                MUI.List,
                { dense: true },
                filteredCatalog.length === 0
                  ? e(MUI.ListItem, null, e(MUI.ListItemText, { primary: this.t("empty.folder", "No items found") }))
                  : filteredCatalog.map(function (feed, idx) {
                      var alreadyAdded = activeUrlSet.has(feed.url);
                      return e(
                        MUI.ListItem,
                        { key: feed.url + "-" + idx, divider: true },
                        e(MUI.ListItemText, {
                          primary: feed.name + " [" + feed.topic + "]",
                          secondary: feed.registry + " · " + feed.url,
                          primaryTypographyProps: { noWrap: true },
                          secondaryTypographyProps: { noWrap: true }
                        }),
                        e(
                          MUI.ListItemSecondaryAction,
                          null,
                          e(
                            MUI.IconButton,
                            {
                              edge: "end",
                              size: "small",
                              disabled: alreadyAdded,
                              onClick: function () {
                                self.persistActiveFeeds(activeFeeds.concat([Object.assign({}, feed)]), "");
                              }
                            },
                            e("span", { style: { fontWeight: "bold", color: alreadyAdded ? "#bdbdbd" : COLOR_DARK } }, "+")
                          )
                        )
                      );
                    })
              )
            )
          ),
          // RIGHT PANEL: Active Feeds
          e(
            "div",
            { style: { flex: 1, minWidth: 0, display: "flex", flexDirection: "column" } },
            e(
              MUI.Typography,
              { variant: "subtitle2", style: { color: COLOR_DARK, marginBottom: "0.6rem", fontWeight: 600 } },
              this.t("active.feeds", "Active Feeds") + " — " + displayLang + " (" + visibleActiveFeeds.length + ")"
            ),
            e(
              "div",
              { style: { height: "28.1rem", overflow: "auto", border: "1px solid #d0d7de", borderRadius: "4px", backgroundColor: "#fff" } },
              e(
                MUI.List,
                { dense: true },
                visibleActiveFeeds.length === 0
                  ? e(MUI.ListItem, null, e(MUI.ListItemText, { primary: this.t("empty.folder", "No items found") }))
                  : visibleActiveFeeds.map(function (feed, idx) {
                      return e(
                        MUI.ListItem,
                        { key: feed.url + "-" + idx, divider: true },
                        e(MUI.ListItemText, {
                          primary: feed.name + " [" + feed.topic + "]",
                          secondary: feed.url,
                          primaryTypographyProps: { noWrap: true },
                          secondaryTypographyProps: { noWrap: true },
                          style: { paddingRight: "4.5rem" }
                        }),
                        e(
                          MUI.ListItemSecondaryAction,
                          null,
                          e(
                            MUI.IconButton,
                            {
                              size: "small",
                              disabled: idx === 0,
                              onClick: function () { self.handleMoveFeed(idx, -1); }
                            },
                            e("span", { style: { fontSize: "0.75rem", color: COLOR_MEDIUM } }, "▲")
                          ),
                          e(
                            MUI.IconButton,
                            {
                              size: "small",
                              disabled: idx === visibleActiveFeeds.length - 1,
                              onClick: function () { self.handleMoveFeed(idx, 1); }
                            },
                            e("span", { style: { fontSize: "0.75rem", color: COLOR_MEDIUM } }, "▼")
                          ),
                          e(
                            MUI.IconButton,
                            {
                              edge: "end",
                              size: "small",
                              onClick: function () { self.handleRemoveFeed(feed.url); }
                            },
                            e("span", { style: { fontSize: "0.85rem" } }, "✕")
                          )
                        )
                      );
                    })
              )
            )
          )
        ),
        // Custom Feed Row
        e(
          "div",
          { style: { marginTop: "1rem", display: "flex", gap: "1.2rem", alignItems: "center" } },
          e(
            "div",
            { style: { flex: 1, minWidth: 0, display: "flex", gap: "0.5rem" } },
            e(MUI.TextField, {
              size: "small",
              variant: "outlined",
              label: this.t("custom.feed.name", "Custom Feed Name"),
              value: this.state.customName,
              onChange: function (ev) { self.setState({ customName: ev.target.value }); },
              InputProps: { style: { height: "2.5rem" } },
              style: { flex: 2 }
            }),
            e(MUI.TextField, {
              size: "small",
              variant: "outlined",
              label: topicLabel,
              value: this.state.customTopic,
              onChange: function (ev) { self.setState({ customTopic: ev.target.value }); },
              InputProps: { style: { height: "2.5rem" } },
              style: { flex: 1 }
            })
          ),
          e(
            "div",
            { style: { flex: 1, minWidth: 0, display: "flex", gap: "0.6rem", alignItems: "center" } },
            e(MUI.TextField, {
              size: "small",
              variant: "outlined",
              label: this.t("rss.atom.feed.url", "RSS / Atom Feed URL"),
              value: this.state.customUrl,
              onChange: function (ev) { self.setState({ customUrl: ev.target.value }); },
              InputProps: { style: { height: "2.5rem" } },
              style: { flex: 1 }
            }),
            e(
              MUI.Button,
              {
                variant: "contained",
                className: classes.addButton,
                style: {
                  height: "2.5rem",
                  marginTop: 0,
                  marginBottom: 0,
                  padding: "0 1rem",
                  justifyContent: "center",
                  whiteSpace: "nowrap"
                },
                disabled: !this.state.customUrl.trim(),
                onClick: this.handleAddCustomFeed
              },
              this.t("add.custom", "Add Custom") + " +"
            )
          )
        )
      );
    }

    render() {
      var e = React.createElement;
      var subTab = this.state.subTab;
      var statusMessage = this.state.statusMessage;
      var self = this;

      return e(
        "div",
        { style: { display: "flex", flexDirection: "column", maxWidth: "56rem" } },
        e(
          MUI.Tabs,
          {
            value: subTab,
            onChange: function (_, val) { self.setState({ subTab: val, statusMessage: "" }); },
            TabIndicatorProps: { style: { backgroundColor: COLOR_DARK } },
            style: { borderBottom: "1px solid #d0d7de" }
          },
          e(MUI.Tab, { label: this.t("configuration", "Configuration") }),
          e(MUI.Tab, { label: this.t("news.feeds.editor", "News Feeds Editor") })
        ),
        statusMessage
          ? e(
              MUI.Typography,
              { variant: "body2", style: { color: COLOR_DARK, marginTop: "0.8rem", fontWeight: 500 } },
              statusMessage
            )
          : null,
        subTab === 0 ? this.renderConfigTab() : this.renderFeedsEditorTab()
      );
    }
  }

  window.PeppyPluginConfigs.register("news", NewsPluginConfig);
})();
