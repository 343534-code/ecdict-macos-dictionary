<?xml version="1.0" encoding="UTF-8"?>
<xsl:stylesheet xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
				xmlns:d="http://www.apple.com/DTDs/DictionaryService-1.0.rng"
				version="1.0">
<xsl:output method="xml" encoding="UTF-8" indent="no"
	doctype-public="-//W3C//DTD XHTML 1.1//EN"
	doctype-system="http://www.w3.org/TR/xhtml11/DTD/xhtml11.dtd" />

<!--
	ECDICT macOS Dictionary v2.0 preferences XSLT 1.0 stylesheet (version = 4).
	DictionaryServices supplies external parameters matching DCSDictionaryDefaultPrefs
	and MyDictionary_prefs.html (radios: $typography, $density, $pronunciation;
	checkboxes: $display-<value>, without extra hyphens in <value> due to Apple SetPrefs.js).
	Defaults below match MyInfo.plist.
-->
<xsl:param name="typography" select="'0'" />
<xsl:param name="density" select="'0'" />
<xsl:param name="pronunciation" select="'0'" />
<xsl:param name="display-web" select="'1'" />
<xsl:param name="display-ranks" select="'1'" />
<xsl:param name="display-endef" select="'0'" />
<xsl:param name="display-inflections" select="'1'" />
<xsl:param name="display-exams" select="'1'" />
<xsl:param name="display-frequency" select="'1'" />

<!-- Inject typography and density preference classes into .entry-root -->
<xsl:template match="*[local-name()='div' and contains(concat(' ', normalize-space(@class), ' '), ' entry-root ')]">
	<xsl:variable name="style-class">
		<xsl:choose>
			<xsl:when test="$typography = '1'">entry-style-editorial-sans</xsl:when>
			<xsl:otherwise>entry-style-editorial-serif</xsl:otherwise>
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
	<xsl:if test="$display-endef = '1'">
		<xsl:copy>
			<xsl:apply-templates select="@*|node()" />
		</xsl:copy>
	</xsl:if>
</xsl:template>

<!-- Normalize WordNet shorthand POS labels inside .en-pos (a./s. -> adj., r. -> adv.) -->
<xsl:template match="*[contains(concat(' ', normalize-space(@class), ' '), ' en-pos ') and ancestor::*[contains(concat(' ', normalize-space(@class), ' '), ' en-list ')]]">
	<xsl:copy>
		<xsl:apply-templates select="@*" />
		<xsl:variable name="pos" select="normalize-space(.)" />
		<xsl:choose>
			<xsl:when test="$pos = 'a.' or $pos = 's.'">adj.</xsl:when>
			<xsl:when test="$pos = 'r.'">adv.</xsl:when>
			<xsl:otherwise><xsl:value-of select="$pos" /></xsl:otherwise>
		</xsl:choose>
	</xsl:copy>
</xsl:template>

<!-- Upgrade legacy unparsed WordNet POS prefixes (n/v/s/r/s./r./a. and sibling-guarded a) inside .en-list -->
<xsl:template match="*[local-name()='li' and not(*) and parent::*[contains(concat(' ', normalize-space(@class), ' '), ' en-list ')]]">
	<xsl:variable name="raw" select="string(.)" />
	<xsl:variable name="has-bare-wn" select="boolean(parent::*/*[local-name()='li' and not(*) and (starts-with(., 'n ') or starts-with(., 'v ') or starts-with(., 's ') or starts-with(., 'r '))])" />
	<xsl:copy>
		<xsl:apply-templates select="@*" />
		<xsl:choose>
			<xsl:when test="starts-with($raw, 'n ') and string-length($raw) &gt; 2">
				<xsl:element name="span" namespace="{namespace-uri()}"><xsl:attribute name="class">en-pos</xsl:attribute>n.</xsl:element>
				<xsl:value-of select="substring($raw, 3)" />
			</xsl:when>
			<xsl:when test="starts-with($raw, 'v ') and string-length($raw) &gt; 2">
				<xsl:element name="span" namespace="{namespace-uri()}"><xsl:attribute name="class">en-pos</xsl:attribute>v.</xsl:element>
				<xsl:value-of select="substring($raw, 3)" />
			</xsl:when>
			<xsl:when test="starts-with($raw, 's. ') and string-length($raw) &gt; 3">
				<xsl:element name="span" namespace="{namespace-uri()}"><xsl:attribute name="class">en-pos</xsl:attribute>adj.</xsl:element>
				<xsl:value-of select="substring($raw, 4)" />
			</xsl:when>
			<xsl:when test="starts-with($raw, 's ') and string-length($raw) &gt; 2">
				<xsl:element name="span" namespace="{namespace-uri()}"><xsl:attribute name="class">en-pos</xsl:attribute>adj.</xsl:element>
				<xsl:value-of select="substring($raw, 3)" />
			</xsl:when>
			<xsl:when test="starts-with($raw, 'a. ') and string-length($raw) &gt; 3">
				<xsl:element name="span" namespace="{namespace-uri()}"><xsl:attribute name="class">en-pos</xsl:attribute>adj.</xsl:element>
				<xsl:value-of select="substring($raw, 4)" />
			</xsl:when>
			<xsl:when test="$has-bare-wn and starts-with($raw, 'a ') and string-length($raw) &gt; 2">
				<xsl:element name="span" namespace="{namespace-uri()}"><xsl:attribute name="class">en-pos</xsl:attribute>adj.</xsl:element>
				<xsl:value-of select="substring($raw, 3)" />
			</xsl:when>
			<xsl:when test="starts-with($raw, 'r. ') and string-length($raw) &gt; 3">
				<xsl:element name="span" namespace="{namespace-uri()}"><xsl:attribute name="class">en-pos</xsl:attribute>adv.</xsl:element>
				<xsl:value-of select="substring($raw, 4)" />
			</xsl:when>
			<xsl:when test="starts-with($raw, 'r ') and string-length($raw) &gt; 2">
				<xsl:element name="span" namespace="{namespace-uri()}"><xsl:attribute name="class">en-pos</xsl:attribute>adv.</xsl:element>
				<xsl:value-of select="substring($raw, 3)" />
			</xsl:when>
			<xsl:otherwise>
				<xsl:value-of select="$raw" />
			</xsl:otherwise>
		</xsl:choose>
	</xsl:copy>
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

<!-- Wrap legacy flat (.inflect-role + .inflect-link) pairs into atomic .inflect-item spans -->
<xsl:template match="*[contains(concat(' ', normalize-space(@class), ' '), ' inflect-role ') and not(parent::*[contains(concat(' ', normalize-space(@class), ' '), ' inflect-item ')]) and following-sibling::*[1][contains(concat(' ', normalize-space(@class), ' '), ' inflect-link ')]]">
	<xsl:element name="span" namespace="{namespace-uri()}">
		<xsl:attribute name="class">inflect-item</xsl:attribute>
		<xsl:copy>
			<xsl:apply-templates select="@*|node()" />
		</xsl:copy>
		<xsl:for-each select="following-sibling::*[1]">
			<xsl:copy>
				<xsl:apply-templates select="@*|node()" />
			</xsl:copy>
		</xsl:for-each>
	</xsl:element>
</xsl:template>

<xsl:template match="*[contains(concat(' ', normalize-space(@class), ' '), ' inflect-link ') and not(parent::*[contains(concat(' ', normalize-space(@class), ' '), ' inflect-item ')]) and preceding-sibling::*[1][contains(concat(' ', normalize-space(@class), ' '), ' inflect-role ')]]" />

<!-- Wrap legacy plain-text index tokens (e.g. Oxford 3000, 当代语料 #1120) in .index-item -->
<xsl:template match="text()[normalize-space(.) != '' and parent::*[contains(concat(' ', normalize-space(@class), ' '), ' index-ranks ') or contains(concat(' ', normalize-space(@class), ' '), ' index-frequency ')]]">
	<xsl:element name="span" namespace="{namespace-uri(..)}">
		<xsl:attribute name="class">index-item</xsl:attribute>
		<xsl:value-of select="." />
	</xsl:element>
</xsl:template>

<!-- Split legacy plain-text exam tags ('考研 · CET4 · ...') into atomic .exam-item spans -->
<xsl:template match="*[contains(concat(' ', normalize-space(@class), ' '), ' footer-v ') and parent::*[contains(concat(' ', normalize-space(@class), ' '), ' footer-row-exams ')] and not(*)]">
	<xsl:copy>
		<xsl:apply-templates select="@*" />
		<xsl:call-template name="split-exam-items">
			<xsl:with-param name="text" select="." />
			<xsl:with-param name="ns" select="namespace-uri()" />
		</xsl:call-template>
	</xsl:copy>
</xsl:template>

<xsl:template name="split-exam-items">
	<xsl:param name="text" />
	<xsl:param name="ns" />
	<xsl:choose>
		<xsl:when test="contains($text, ' · ')">
			<xsl:element name="span" namespace="{$ns}">
				<xsl:attribute name="class">exam-item</xsl:attribute>
				<xsl:value-of select="substring-before($text, ' · ')" />
			</xsl:element>
			<xsl:element name="span" namespace="{$ns}">
				<xsl:attribute name="class">dot-sep</xsl:attribute>
				<xsl:text>·</xsl:text>
			</xsl:element>
			<xsl:call-template name="split-exam-items">
				<xsl:with-param name="text" select="substring-after($text, ' · ')" />
				<xsl:with-param name="ns" select="$ns" />
			</xsl:call-template>
		</xsl:when>
		<xsl:when test="normalize-space($text) != ''">
			<xsl:element name="span" namespace="{$ns}">
				<xsl:attribute name="class">exam-item</xsl:attribute>
				<xsl:value-of select="$text" />
			</xsl:element>
		</xsl:when>
	</xsl:choose>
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
