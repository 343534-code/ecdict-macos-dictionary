<?xml version="1.0" encoding="UTF-8"?>
<xsl:stylesheet xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
				xmlns:d="http://www.apple.com/DTDs/DictionaryService-1.0.rng"
				version="1.0">
<xsl:output method="xml" encoding="UTF-8" indent="no"
	doctype-public="-//W3C//DTD XHTML 1.1//EN"
	doctype-system="http://www.w3.org/TR/xhtml11/DTD/xhtml11.dtd" />

<!--
	ECDICT macOS Dictionary v2.0 preferences XSLT 1.0 stylesheet (version = 3).
	DictionaryServices supplies external parameters matching DCSDictionaryDefaultPrefs
	and MyDictionary_prefs.html (radios: $typography, $density, $pronunciation;
	checkboxes: $display-<value>). Defaults below match MyInfo.plist.
-->
<xsl:param name="typography" select="'0'" />
<xsl:param name="density" select="'0'" />
<xsl:param name="pronunciation" select="'0'" />
<xsl:param name="display-web" select="'1'" />
<xsl:param name="display-ranks" select="'1'" />
<xsl:param name="display-en-def" select="'0'" />
<xsl:param name="display-inflections" select="'1'" />
<xsl:param name="display-exams" select="'1'" />
<xsl:param name="display-frequency" select="'1'" />

<!-- Inject typography and density preference classes into .entry-root -->
<xsl:template match="*[local-name()='div' and contains(concat(' ', normalize-space(@class), ' '), ' entry-root ')]">
	<xsl:variable name="style-class">
		<xsl:choose>
			<xsl:when test="$typography = '1'">entry-style-editorial-serif</xsl:when>
			<xsl:otherwise>entry-style-editorial-sans</xsl:otherwise>
		</xsl:choose>
	</xsl:variable>
	<xsl:variable name="density-class">
		<xsl:choose>
			<xsl:when test="$density = '1'">entry-density-compact</xsl:when>
			<xsl:otherwise>entry-density-standard</xsl:otherwise>
		</xsl:choose>
	</xsl:variable>
	<xsl:copy>
		<xsl:apply-templates select="@*[local-name() != 'class']" />
		<xsl:attribute name="class">
			<xsl:value-of select="concat(normalize-space(@class), ' ', $style-class, ' ', $density-class)" />
		</xsl:attribute>
		<xsl:apply-templates select="node()" />
	</xsl:copy>
</xsl:template>

<xsl:template match="*[local-name()='h3' and contains(concat(' ', normalize-space(@class), ' '), ' pronunciation ')]">
	<xsl:if test="$pronunciation = '0'">
		<xsl:copy>
			<xsl:apply-templates select="@*|node()" />
		</xsl:copy>
	</xsl:if>
</xsl:template>

<xsl:template match="*[contains(concat(' ', normalize-space(@class), ' '), ' lemma-banner ')]">
	<xsl:if test="$display-inflections = '1'">
		<xsl:copy>
			<xsl:apply-templates select="@*|node()" />
		</xsl:copy>
	</xsl:if>
</xsl:template>

<!-- Only hide secondary [网络] senses; .sense-web-only entries are always preserved -->
<xsl:template match="*[contains(concat(' ', normalize-space(@class), ' '), ' sense-web-secondary ')]">
	<xsl:if test="$display-web = '1'">
		<xsl:copy>
			<xsl:apply-templates select="@*|node()" />
		</xsl:copy>
	</xsl:if>
</xsl:template>

<!-- Omit .loose-section completely when hiding secondary [网络] leaves zero visible items -->
<xsl:template match="*[local-name()='section' and contains(concat(' ', normalize-space(@class), ' '), ' loose-section ')]">
	<xsl:variable name="has-visible-item">
		<xsl:for-each select=".//*[local-name()='li']">
			<xsl:variable name="cls" select="concat(' ', normalize-space(@class), ' ')" />
			<xsl:choose>
				<xsl:when test="contains($cls, ' sense-web-secondary ')">
					<xsl:if test="$display-web = '1'">1</xsl:if>
				</xsl:when>
				<xsl:otherwise>1</xsl:otherwise>
			</xsl:choose>
		</xsl:for-each>
	</xsl:variable>
	<xsl:if test="string-length($has-visible-item) &gt; 0">
		<xsl:copy>
			<xsl:apply-templates select="@*|node()" />
		</xsl:copy>
	</xsl:if>
</xsl:template>

<xsl:template match="*[contains(concat(' ', normalize-space(@class), ' '), ' en-block ')]">
	<xsl:if test="$display-en-def = '1'">
		<xsl:copy>
			<xsl:apply-templates select="@*|node()" />
		</xsl:copy>
	</xsl:if>
</xsl:template>

<xsl:template match="*[contains(concat(' ', normalize-space(@class), ' '), ' footer-row-inflections ')]">
	<xsl:if test="$display-inflections = '1'">
		<xsl:copy>
			<xsl:apply-templates select="@*|node()" />
		</xsl:copy>
	</xsl:if>
</xsl:template>

<xsl:template match="*[contains(concat(' ', normalize-space(@class), ' '), ' footer-row-exams ')]">
	<xsl:if test="$display-exams = '1'">
		<xsl:copy>
			<xsl:apply-templates select="@*|node()" />
		</xsl:copy>
	</xsl:if>
</xsl:template>

<!-- Index row aggregates ranks and frequency; omit row if neither side is visible -->
<xsl:template match="*[contains(concat(' ', normalize-space(@class), ' '), ' footer-row-index ')]">
	<xsl:variable name="show-ranks" select="$display-ranks = '1' and boolean(.//*[contains(concat(' ', normalize-space(@class), ' '), ' index-ranks ')])" />
	<xsl:variable name="show-freq" select="$display-frequency = '1' and boolean(.//*[contains(concat(' ', normalize-space(@class), ' '), ' index-frequency ')])" />
	<xsl:if test="$show-ranks or $show-freq">
		<xsl:copy>
			<xsl:apply-templates select="@*|node()" />
		</xsl:copy>
	</xsl:if>
</xsl:template>

<xsl:template match="*[contains(concat(' ', normalize-space(@class), ' '), ' index-ranks ')]">
	<xsl:if test="$display-ranks = '1'">
		<xsl:copy>
			<xsl:apply-templates select="@*|node()" />
		</xsl:copy>
	</xsl:if>
</xsl:template>

<xsl:template match="*[contains(concat(' ', normalize-space(@class), ' '), ' index-frequency ')]">
	<xsl:if test="$display-frequency = '1'">
		<xsl:copy>
			<xsl:apply-templates select="@*|node()" />
		</xsl:copy>
	</xsl:if>
</xsl:template>

<!-- Emit middle dot separator only when both index sides are present and enabled -->
<xsl:template match="*[contains(concat(' ', normalize-space(@class), ' '), ' index-join ')]">
	<xsl:if test="$display-ranks = '1' and $display-frequency = '1' and boolean(preceding-sibling::*[contains(concat(' ', normalize-space(@class), ' '), ' index-ranks ')]) and boolean(following-sibling::*[contains(concat(' ', normalize-space(@class), ' '), ' index-frequency ')])">
		<xsl:copy>
			<xsl:apply-templates select="@*|node()" />
		</xsl:copy>
	</xsl:if>
</xsl:template>

<!-- Omit <footer class="entry-footer"> completely when all footer rows are hidden or empty -->
<xsl:template match="*[local-name()='footer' and contains(concat(' ', normalize-space(@class), ' '), ' entry-footer ')]">
	<xsl:variable name="has-visible-row">
		<xsl:for-each select="*">
			<xsl:variable name="cls" select="concat(' ', normalize-space(@class), ' ')" />
			<xsl:choose>
				<xsl:when test="contains($cls, ' footer-row-inflections ')">
					<xsl:if test="$display-inflections = '1'">1</xsl:if>
				</xsl:when>
				<xsl:when test="contains($cls, ' footer-row-exams ')">
					<xsl:if test="$display-exams = '1'">1</xsl:if>
				</xsl:when>
				<xsl:when test="contains($cls, ' footer-row-index ')">
					<xsl:if test="($display-ranks = '1' and boolean(.//*[contains(concat(' ', normalize-space(@class), ' '), ' index-ranks ')])) or ($display-frequency = '1' and boolean(.//*[contains(concat(' ', normalize-space(@class), ' '), ' index-frequency ')]))">1</xsl:if>
				</xsl:when>
				<xsl:otherwise>1</xsl:otherwise>
			</xsl:choose>
		</xsl:for-each>
	</xsl:variable>
	<xsl:if test="string-length($has-visible-row) &gt; 0">
		<xsl:copy>
			<xsl:apply-templates select="@*|node()" />
		</xsl:copy>
	</xsl:if>
</xsl:template>

<!-- Default identity rule for all other nodes and attributes -->
<xsl:template match="@*|node()">
	<xsl:copy>
		<xsl:apply-templates select="@*|node()" />
	</xsl:copy>
</xsl:template>

</xsl:stylesheet>
