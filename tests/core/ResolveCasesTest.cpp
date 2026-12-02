// The cases tests/resolve_cases.json shares with the Settings app's port of
// resolveSettings (settings/resolve.py), so the two can't drift.

#include "core/Settings.hpp"

#include <glaze/glaze.hpp>
#include <gtest/gtest.h>

#include <format>
#include <fstream>
#include <map>
#include <sstream>
#include <stdexcept>
#include <string>
#include <variant>
#include <vector>

using threecol::LayoutOpts;
using threecol::RowLimit;
using threecol::Settings;

namespace {

    // A setting's value as the case file writes it: a number, true / false,
    // or a word ("unlimited", "left").
    using Value  = std::variant<bool, double, std::string>;
    using Values = std::map<std::string, Value>;

    struct WarningCase {
        std::string rule;
        bool        workspace = false; // caused by the workspace's layout_opts

        friend bool operator==(const WarningCase&, const WarningCase&) = default;
    };

    struct ResolveCase {
        std::string              name;
        Values                   global;
        Values                   layout_opts;
        Values                   resolved;
        std::vector<WarningCase> warnings;
    };

    struct CaseFile {
        std::string              about;
        std::vector<ResolveCase> cases;
    };

    // The workspace the cases resolve, as warnings name it.
    constexpr std::string_view WORKSPACE = "3";

    std::vector<ResolveCase> loadCases() {
        std::ifstream      in{THREECOL_RESOLVE_CASES};
        std::ostringstream text;
        text << in.rdbuf();
        CaseFile file;
        if (const auto error = glz::read_json(file, text.str()))
            throw std::runtime_error(glz::format_error(error, text.str()));
        return file.cases;
    }

    RowLimit rowLimit(const Value& value) {
        if (std::holds_alternative<std::string>(value))
            return RowLimit::unlimited();
        return RowLimit{static_cast<int>(std::get<double>(value))};
    }

    Settings settingsOf(const Values& global) {
        Settings settings;
        for (const auto& [key, value] : global) {
            if (key == "left_width")
                settings.leftWidth = std::get<double>(value);
            else if (key == "right_width")
                settings.rightWidth = std::get<double>(value);
            else if (key == "min_width")
                settings.minWidth = std::get<double>(value);
            else if (key == "min_master_width")
                settings.minMasterWidth = std::get<double>(value);
            else if (key == "min_row_height")
                settings.minRowHeight = std::get<double>(value);
            else if (key == "left_rows")
                settings.leftRows = rowLimit(value);
            else if (key == "right_rows")
                settings.rightRows = rowLimit(value);
            else if (key == "centre_master")
                settings.centreMaster = std::get<bool>(value);
            else
                throw std::invalid_argument("no such global in the cases: " + key);
        }
        return settings;
    }

    // layout_opts as Hyprland hands them over: text.
    LayoutOpts layoutOptsOf(const Values& opts) {
        LayoutOpts out;
        for (const auto& [key, value] : opts) {
            if (const auto* flag = std::get_if<bool>(&value))
                out[key] = *flag ? "true" : "false";
            else if (const auto* number = std::get_if<double>(&value))
                out[key] = std::format("{}", *number);
            else
                out[key] = std::get<std::string>(value);
        }
        return out;
    }

    // Which rule a warning reports, from the plugin's wording.
    std::string ruleOf(const std::string& warning) {
        for (const auto& [rule, words] :
             {std::pair{"centre_needs_sides", "needs both side zones"}, std::pair{"centre_equal_widths", "needs equal side widths"}, std::pair{"min_width", "is below min_width"},
              std::pair{"min_master_width", "less than min_master_width"}, std::pair{"row_limit", "doesn't fit min_row_height"}})
            if (warning.find(words) != std::string::npos)
                return rule;
        return "unknown: " + warning;
    }

    class ResolveCases : public testing::TestWithParam<ResolveCase> {};

}

TEST_P(ResolveCases, ResolveAsTheCaseFileSays) {
    const auto& c        = GetParam();
    const auto  resolved = threecol::resolveSettings(settingsOf(c.global), layoutOptsOf(c.layout_opts), WORKSPACE);
    const auto& s        = resolved.settings;

    for (const auto& [key, want] : c.resolved) {
        if (key == "left_width")
            EXPECT_NEAR(s.leftWidth, std::get<double>(want), 1e-9) << key;
        else if (key == "right_width")
            EXPECT_NEAR(s.rightWidth, std::get<double>(want), 1e-9) << key;
        else if (key == "left_rows")
            EXPECT_EQ(s.leftRows, rowLimit(want)) << key;
        else if (key == "right_rows")
            EXPECT_EQ(s.rightRows, rowLimit(want)) << key;
        else if (key == "centre_master")
            EXPECT_EQ(s.centreMaster, std::get<bool>(want)) << key;
        else
            ADD_FAILURE() << "no such resolved value in the cases: " << key;
    }

    const auto               prefix = std::format("workspace {}: ", WORKSPACE);
    std::vector<WarningCase> warnings;
    for (const auto& warning : resolved.warnings)
        warnings.push_back({ruleOf(warning), warning.starts_with(prefix)});
    EXPECT_EQ(warnings, c.warnings);
}

INSTANTIATE_TEST_SUITE_P(SharedCases, ResolveCases, testing::ValuesIn(loadCases()), [](const auto& info) {
    std::string name;
    for (const char ch : info.param.name)
        name += std::isalnum(static_cast<unsigned char>(ch)) ? ch : '_';
    return name;
});
