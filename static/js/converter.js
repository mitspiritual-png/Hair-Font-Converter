// JavaScript logic for Hari Font Converter

let activeLanguage = "gujarati";
let remainingAttempts = -1;
let maxFreeChar = 200;

// Initialize options and events on document ready
$(document).ready(function() {
    // 1. Setup sidebar language buttons
    $(".lang-btn").on("click", function() {
        $(".lang-btn").removeClass("active");
        $(this).addClass("active");
        
        activeLanguage = $(this).data("lang");
        setupLanguageWorkspace();
    });

    // 2. Setup font change event previews
    $("#drpNonUnicodeFont, #drpUnicodeFont").on("change", function() {
        updateTextareaStyles();
    });

    // 3. Enforce character limits for free users on keyup/paste
    $("#txtNonUnicode, #txtUnicode").on("input propertychange", function() {
        const text = $(this).val();
        const charsSpan = $(this).attr("id") === "txtNonUnicode" ? "#lblNonUnicodeChars" : "#lblUnicodeChars";
        $(charsSpan).text("Characters: " + text.length);
        
        if (!isSubscriber && text.length > maxFreeChar) {
            const truncated = text.substring(0, maxFreeChar);
            $(this).val(truncated);
            $(charsSpan).text("Characters: " + maxFreeChar);
            
            $("#lblWarning").html("Free Version limit: Your text was truncated to " + maxFreeChar + " characters. Subscribe to convert unlimited text!")
                            .removeClass()
                            .addClass("warning-bar warning-bar-danger");
        }
    });

    // 4. Setup Conversion Buttons
    $("#btnNonUnicodeToUnicode").on("click", function() {
        performConversion(true);
    });

    $("#btnUnicodeToNonUnicode").on("click", function() {
        performConversion(false);
    });

    // Initialize Gujarati layout
    setupLanguageWorkspace();
    
    // If guest (free) user, trigger the initial API call to load remaining attempts count
    if (!isSubscriber) {
        initFreeAttemptsSession();
    }
});

// Load the dropdown options for the selected language
function setupLanguageWorkspace() {
    const title = activeLanguage.charAt(0).toUpperCase() + activeLanguage.slice(1) + " Font Converter";
    $("#workspace-title").text(title);
    
    // Clear dropdowns
    const $nonUniSelect = $("#drpNonUnicodeFont");
    const $uniSelect = $("#drpUnicodeFont");
    
    $nonUniSelect.empty();
    $uniSelect.empty();
    
    const fonts = FONT_DATA[activeLanguage] || [];
    
    // Populate
    fonts.forEach(function(font) {
        $nonUniSelect.append(new Option(font.text, font.value));
        $uniSelect.append(new Option(font.text, font.value));
    });
    
    // Select defaults: usually first non-unicode option and "unicode" for unicode select
    if (fonts.length > 0) {
        // Try to find unicode option for drpUnicodeFont
        const unicodeOpt = fonts.find(f => f.value === "unicode");
        if (unicodeOpt) {
            $uniSelect.val("unicode");
        }
        
        // Find a standard legacy font for non-unicode select (first non-unicode option)
        const nonUniOpt = fonts.find(f => f.value !== "unicode");
        if (nonUniOpt) {
            $nonUniSelect.val(nonUniOpt.value);
        }
    }
    
    // Clear textareas
    $("#txtNonUnicode").val("");
    $("#txtUnicode").val("");
    $("#lblNonUnicodeChars").text("Characters: 0");
    $("#lblUnicodeChars").text("Characters: 0");
    
    updateTextareaStyles();
}

// Update fonts on textareas dynamically if preview classes are needed
function updateTextareaStyles() {
    const nonUniFont = $("#drpNonUnicodeFont").val();
    const uniFont = $("#drpUnicodeFont").val();
    
    // Remove previous classes
    $("#txtNonUnicode").removeClass();
    $("#txtUnicode").removeClass();
    
    // Add base classes and specific font class
    $("#txtNonUnicode").addClass("converter-textarea " + activeLanguage + " " + activeLanguage + "-" + nonUniFont);
    $("#txtUnicode").addClass("converter-textarea " + activeLanguage + " " + activeLanguage + "-" + uniFont);
}

// Init direct API session for free users to establish attempts count
function initFreeAttemptsSession() {
    const payload = {
        Language: activeLanguage,
        FromFont: "unicode",
        ToFont: "unicode",
        Data: "",
        Context: "",
        RemainingAttemptCount: -1,
        MaxChar: 200
    };
    
    $.ajax({
        type: "POST",
        url: "https://api2.pramukhfontconverter.com/freeweb/convert",
        data: JSON.stringify(payload),
        contentType: "application/json",
        dataType: 'json',
        success: function(data) {
            if (typeof data.RemainingAttemptCount !== 'undefined') {
                remainingAttempts = data.RemainingAttemptCount;
                updateFreeWarningAlert();
            }
        },
        error: function() {
            $("#lblWarning").html("Connection error. Free conversions are currently offline. Please try again later.")
                            .removeClass()
                            .addClass("warning-bar warning-bar-danger");
        }
    });
}

// Update the alert block showing remaining attempts for free users
function updateFreeWarningAlert() {
    if (remainingAttempts > 0) {
        $("#lblWarning").html("Free Version: 200 characters limit. You have " + remainingAttempts + " free conversion attempt(s) left today.")
                        .removeClass()
                        .addClass("warning-bar warning-bar-warning");
        $("#btnNonUnicodeToUnicode, #btnUnicodeToNonUnicode").prop("disabled", false);
    } else {
        $("#lblWarning").html("You have exhausted all 20 free attempts. Please subscribe to unlock unlimited conversions!")
                        .removeClass()
                        .addClass("warning-bar warning-bar-danger");
        $("#btnNonUnicodeToUnicode, #btnUnicodeToNonUnicode").prop("disabled", true);
    }
}

// Run translation
function performConversion(isForward) {
    const fromFont = isForward ? $("#drpNonUnicodeFont").val() : $("#drpUnicodeFont").val();
    const toFont = isForward ? $("#drpUnicodeFont").val() : $("#drpNonUnicodeFont").val();
    const sourceTa = isForward ? "#txtNonUnicode" : "#txtUnicode";
    const destTa = isForward ? "#txtUnicode" : "#txtNonUnicode";
    const sourceText = $(sourceTa).val().trim();
    
    if (fromFont === toFont) {
        alert("Please select different fonts from the lists.");
        return;
    }
    if (sourceText.length === 0) {
        alert("Please type or paste text to convert.");
        return;
    }
    
    // Set loading
    const $btn = isForward ? $("#btnNonUnicodeToUnicode") : $("#btnUnicodeToNonUnicode");
    const originalText = $btn.text();
    $btn.text("Converting...").prop("disabled", true);
    
    if (isSubscriber) {
        // PREMIUM SUBSCRIBER FLOW: Route through our backend proxy (unlimited size)
        $.ajax({
            type: "POST",
            url: "/api/convert",
            data: JSON.stringify({
                language: activeLanguage,
                from_font: fromFont,
                to_font: toFont,
                text: sourceText
            }),
            contentType: "application/json",
            dataType: 'json',
            success: function(data) {
                $btn.text(originalText).prop("disabled", false);
                if (data.success) {
                    $(destTa).val(data.converted_text);
                    const destChars = isForward ? "#lblUnicodeChars" : "#lblNonUnicodeChars";
                    $(destChars).text("Characters: " + data.converted_text.length);
                } else {
                    alert("Conversion failed: " + data.error);
                }
            },
            error: function(xhr) {
                $btn.text(originalText).prop("disabled", false);
                let errText = "Server connection error.";
                if (xhr.responseJSON && xhr.responseJSON.error) {
                    errText = xhr.responseJSON.error;
                }
                alert("Error during conversion: " + errText);
            }
        });
    } else {
        // FREE GUEST FLOW: Call original Pramukh API directly
        if (remainingAttempts === 0) {
            alert("No free attempts left. Please sign in or try again tomorrow.");
            $btn.text(originalText).prop("disabled", false);
            return;
        }
        
        const payload = {
            Language: activeLanguage,
            FromFont: fromFont,
            ToFont: toFont,
            Data: sourceText,
            Context: destTa.replace("#", ""), // e.g. "txtUnicode"
            RemainingAttemptCount: remainingAttempts,
            MaxChar: maxFreeChar
        };
        
        $.ajax({
            type: "POST",
            url: "https://api2.pramukhfontconverter.com/freeweb/convert",
            data: JSON.stringify(payload),
            contentType: "application/json",
            dataType: 'json',
            success: function(data) {
                $btn.text(originalText).prop("disabled", false);
                
                if (typeof data.RemainingAttemptCount !== 'undefined') {
                    remainingAttempts = data.RemainingAttemptCount;
                    updateFreeWarningAlert();
                }
                
                if (data.StatusCode === 200 && data.ConvertedData) {
                    $(destTa).val(data.ConvertedData);
                    const destChars = isForward ? "#lblUnicodeChars" : "#lblNonUnicodeChars";
                    $(destChars).text("Characters: " + data.ConvertedData.length);
                } else {
                    alert("Free conversion limit hit or invalid characters.");
                }
            },
            error: function() {
                $btn.text(originalText).prop("disabled", false);
                alert("An error occurred connecting to the font converter service. Please try again.");
            }
        });
    }
}
