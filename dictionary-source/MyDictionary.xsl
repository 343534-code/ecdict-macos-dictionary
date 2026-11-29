<?xml version="1.0" encoding="UTF-8"?>
<xsl:stylesheet xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
				xmlns:d="http://www.apple.com/DTDs/DictionaryService-1.0.rng"
				version="1.0">
<xsl:output method="xml" encoding="UTF-8" indent="no"
	doctype-public="-//W3C//DTD XHTML 1.1//EN"
	doctype-system="http://www.w3.org/TR/xhtml11/DTD/xhtml11.dtd" />

<!--
	ECDICT macOS Dictionary preferences XSLT 1.0 stylesheet.
	DictionaryServices supplies external parameters matching DCSDictionaryDefaultPrefs
	and MyDictionary_prefs.html (radio: $pronunciation; checkboxes: $display-<value>).
	Defaults below match DCSDictionaryDefaultPrefs in MyInfo.plist.
-->
<xsl:param name="pronunciation" select="'0'" />
<xsl:param name="display-ranks" select="'1'" />
<xsl:param name="display-en-def" select="'0'" />
<xsl:param name="display-inflections" select="'1'" />
<xsl:param name="display-exams" select="'1'" />
<xsl:param name="display-frequency" select="'1'" />

<xsl:template match="*[local-name()='h3' and contains(concat(' ', normalize-space(@class), ' '), ' pronunciation ')]">
	<xsl:if test="$pronunciation = '0'">
		<xsl:copy>
			<xsl:apply-templates select="@*|node()" />
		</xsl:copy>
	</xsl:if>
</xsl:template>

<xsl:template match="*[contains(concat(' ', normalize-space(@class), ' '), ' study-ranks ')]">
	<xsl:if test="$display-ranks = '1'">
		<xsl:copy>
			<xsl:apply-templates select="@*|node()" />
		</xsl:copy>
	</xsl:if>
</xsl:template>

<xsl:template match="*[contains(concat(' ', normalize-space(@class), ' '), ' en-definitions ')]">
	<xsl:if test="$display-en-def = '1'">
		<xsl:copy>
			<xsl:apply-templates select="@*|node()" />
		</xsl:copy>
	</xsl:if>
</xsl:template>

<xsl:template match="*[contains(concat(' ', normalize-space(@class), ' '), ' inflections ')]">
	<xsl:if test="$display-inflections = '1'">
		<xsl:copy>
			<xsl:apply-templates select="@*|node()" />
		</xsl:copy>
	</xsl:if>
</xsl:template>

<xsl:template match="*[contains(concat(' ', normalize-space(@class), ' '), ' exam-outline ')]">
	<xsl:if test="$display-exams = '1'">
		<xsl:copy>
			<xsl:apply-templates select="@*|node()" />
		</xsl:copy>
	</xsl:if>
</xsl:template>

<xsl:template match="*[contains(concat(' ', normalize-space(@class), ' '), ' study-meta ')]">
	<xsl:if test="$display-frequency = '1'">
		<xsl:copy>
			<xsl:apply-templates select="@*|node()" />
		</xsl:copy>
	</xsl:if>
</xsl:template>

<!-- Omit .entry-details completely when all of its child sections are hidden by preferences. -->
<xsl:template match="*[local-name()='div' and contains(concat(' ', normalize-space(@class), ' '), ' entry-details ')]">
	<xsl:variable name="has-visible-child">
		<xsl:for-each select="*">
			<xsl:variable name="cls" select="concat(' ', normalize-space(@class), ' ')" />
			<xsl:choose>
				<xsl:when test="contains($cls, ' en-definitions ')">
					<xsl:if test="$display-en-def = '1'">1</xsl:if>
				</xsl:when>
				<xsl:when test="contains($cls, ' inflections ')">
					<xsl:if test="$display-inflections = '1'">1</xsl:if>
				</xsl:when>
				<xsl:when test="contains($cls, ' exam-outline ')">
					<xsl:if test="$display-exams = '1'">1</xsl:if>
				</xsl:when>
				<xsl:when test="contains($cls, ' study-meta ')">
					<xsl:if test="$display-frequency = '1'">1</xsl:if>
				</xsl:when>
				<xsl:otherwise>1</xsl:otherwise>
			</xsl:choose>
		</xsl:for-each>
	</xsl:variable>
	<xsl:if test="string-length($has-visible-child) &gt; 0">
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
